"""Витрина после продаж и истёкшие лоты (работает всегда, отдельного тумблера нет).

После оплаты (через несколько секунд, чтобы Playerok успел сделать проданную копию):

* склад автовыдачи этого лота пуст → уведомление «Склад пуст»; если у склада включено
  «🛑 Снять с продажи при пустом складе» — бот снимает с продажи все лоты этого склада
  (иначе с «Оставлять в продаже» их продолжат покупать без товара);
* привязки автовыдачи сверяются с витриной (новые названия и картинки лотов);
* на уведомление «Новая сделка» ставится реакция: ⚡ — лот остался на витрине,
  👎 — лота на витрине нет (нужно выставить заново или он снят из-за пустого склада).

Раз в час бот смотрит срок выставления лотов на витрине: про лот, который снимут меньше чем
через сутки, — уведомление «⏳ Лот скоро снимут с продажи» с кнопкой «⬆️ Обновить премиум»
(через экран с ценой), один раз на каждый срок выставления.

Раз в несколько часов бот смотрит истёкшие лоты: про каждый новый — уведомление
с кнопкой «🔄 Выставить заново» (платно, через экран с ценой). При первом запуске уже
истёкшие лоты только запоминаются — без уведомлений.
"""
from __future__ import annotations

import asyncio
import contextlib
import datetime
import json
import os

from loguru import logger

from playerokapi.common.enums import EventTypes, ItemDealDirections, ItemStatuses

from .. import stocks
from ..autodelivery_binding import normalize_name
from ..sales_stats import _parse_dt, seller_tz
from ..settings import STORAGE_DIR
from ..storefront import ACTIVE_STATUSES, fetch_items
from ..tg import reactions
from .base import BaseModule

#: Пауза после оплаты перед проверкой витрины.
CHECK_DELAY = 15.0
#: Как часто проверять истёкшие лоты (и первая проверка — через минуту после старта).
EXPIRED_INTERVAL = 6 * 3600
EXPIRED_FIRST_DELAY = 60.0
EXPIRED_SEEN_FILE = os.path.join(STORAGE_DIR, "expired_seen.json")
#: Напоминание «снимут через сутки»: за сколько до снятия, как часто проверять, где помнить.
EXPIRING_WINDOW = 24 * 3600
EXPIRING_INTERVAL = 3600
EXPIRING_FIRST_DELAY = 90.0
EXPIRING_WARNED_FILE = os.path.join(STORAGE_DIR, "expiring_warned.json")


def _find_on_sale(active, match, name):
    """Лот сделки на витрине: по привязке (ID лота), иначе по названию."""
    if match is not None and match.exact:
        item_id = match.lot.item_id or match.key
        for item in active:
            if getattr(item, "id", None) == item_id:
                return item
    wanted = normalize_name(name)
    if not wanted:
        return None
    for item in active:
        if normalize_name(getattr(item, "name", None)) == wanted:
            return item
    return None


class ShowcaseModule(BaseModule):
    name = "showcase"

    def __init__(self, fixer):
        super().__init__(fixer)
        self.delay = CHECK_DELAY
        self._checked_deals: set[str] = set()

    @property
    def enabled(self) -> bool:  # всегда включён
        return True

    # ------------------------------------------------------------------
    # После продажи
    # ------------------------------------------------------------------

    async def on_event(self, event) -> None:
        if event.type is not EventTypes.ITEM_PAID:
            return
        deal = getattr(event, "deal", None)
        if deal is None or not getattr(deal, "id", None) or deal.id in self._checked_deals:
            return
        if deal.direction is not None and deal.direction is not ItemDealDirections.OUT:
            return
        self._checked_deals.add(deal.id)
        self.fixer.spawn(self._after_sale(deal))

    async def _after_sale(self, deal) -> None:
        await asyncio.sleep(self.delay)
        try:
            await self.check_after_sale(deal)
        except Exception:
            logger.exception("[витрина] Проверка после продажи упала (сделка {})", deal.id)

    async def check_after_sale(self, deal) -> None:
        account = self.fixer.account
        notifier = self.fixer.notifier
        if account is None:
            return
        name = getattr(getattr(deal, "item", None), "name", None)
        active = await asyncio.to_thread(fetch_items, account, ACTIVE_STATUSES)
        stocks.refresh(self.fixer, active)
        match = await asyncio.to_thread(stocks.resolve_delivery, self.fixer, deal, True)
        on_sale = _find_on_sale(active, match, name)

        stock = stocks.stock_for_deal(self.fixer, deal)
        if stock is not None and not stocks.is_infinite(self.fixer, stock) \
                and stocks.size(self.fixer, stock) <= 0:
            conf = self.fixer.autodelivery_config.stocks[stock]
            paused = False
            if conf.deactivate_when_empty:
                bound = {lot.item_id or key for key, lot in self.fixer.autodelivery_config.lots_of(stock)}
                if on_sale is not None:
                    bound.add(on_sale.id)
                for item in active:
                    if getattr(item, "id", None) not in bound:
                        continue
                    try:
                        await asyncio.to_thread(account.discontinue_item, item.id)
                        paused = True
                        if on_sale is not None and item.id == on_sale.id:
                            on_sale = None
                        logger.warning("[витрина] Склад «{}» пуст — лот «{}» снят с продажи", stock, item.name)
                    except Exception:
                        logger.exception("[витрина] Не удалось снять с продажи «{}»", item.name)
            manager = getattr(self.fixer, "autodelivery_manager", None)
            result = (getattr(manager, "results", None) or {}).get(deal.id, (None, None))[0]
            # Товар не выдан из-за пустого склада — об этом уже есть «⚠️ Товар не выдан».
            if notifier is not None and (paused or result == "sent"):
                with contextlib.suppress(Exception):
                    await notifier.notify_stock_empty(stock, paused=paused)

        if notifier is not None:
            emoji = reactions.ON_SALE if on_sale is not None else reactions.OFF_SALE
            with contextlib.suppress(Exception):
                await notifier.react_deal(deal.id, emoji)

    # ------------------------------------------------------------------
    # Истёкшие лоты
    # ------------------------------------------------------------------

    async def on_start(self) -> None:
        self.fixer.spawn(self._expired_loop())
        self.fixer.spawn(self._expiring_loop())

    async def _expired_loop(self) -> None:
        await asyncio.sleep(EXPIRED_FIRST_DELAY)
        while True:
            try:
                await self.check_expired()
            except Exception:
                logger.exception("[витрина] Проверка истёкших лотов упала")
            await asyncio.sleep(EXPIRED_INTERVAL)

    @staticmethod
    def _load_seen() -> set[str] | None:
        with contextlib.suppress(Exception):
            if os.path.isfile(EXPIRED_SEEN_FILE):
                with open(EXPIRED_SEEN_FILE, encoding="utf-8") as f:
                    return set(json.load(f))
        return None

    @staticmethod
    def _save_seen(ids: set[str]) -> None:
        with contextlib.suppress(Exception):
            os.makedirs(os.path.dirname(EXPIRED_SEEN_FILE) or ".", exist_ok=True)
            with open(EXPIRED_SEEN_FILE, "w", encoding="utf-8") as f:
                json.dump(sorted(ids), f)

    async def check_expired(self) -> list:
        """Один проход: уведомляет о новых истёкших лотах. Возвращает новые."""
        account = self.fixer.account
        if account is None or not getattr(self.fixer, "playerok_connected", True):
            return []
        expired = await asyncio.to_thread(fetch_items, account, [ItemStatuses.EXPIRED])
        current = {item.id for item in expired if getattr(item, "id", None)}
        seen = self._load_seen()
        # Запоминаем только то, что истёкло сейчас: лот, который выставили и он истёк снова,
        # придёт уведомлением ещё раз.
        self._save_seen(current)
        if seen is None:  # первый запуск — старые истёкшие не присылаем
            return []
        fresh = [item for item in expired if item.id not in seen]
        notifier = self.fixer.notifier
        if notifier is not None:
            for item in fresh:
                with contextlib.suppress(Exception):
                    await notifier.notify_item_expired(item)
        return fresh

    # ------------------------------------------------------------------
    # Напоминание за сутки до снятия по сроку выставления
    # ------------------------------------------------------------------

    async def _expiring_loop(self) -> None:
        await asyncio.sleep(EXPIRING_FIRST_DELAY)
        while True:
            try:
                await self.check_expiring()
            except Exception:
                logger.exception("[витрина] Проверка лотов, которые скоро снимут, упала")
            await asyncio.sleep(EXPIRING_INTERVAL)

    @staticmethod
    def _load_warned() -> dict[str, str]:
        with contextlib.suppress(Exception):
            if os.path.isfile(EXPIRING_WARNED_FILE):
                with open(EXPIRING_WARNED_FILE, encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        return {str(k): str(v) for k, v in data.items()}
        return {}

    @staticmethod
    def _save_warned(warned: dict[str, str]) -> None:
        with contextlib.suppress(Exception):
            os.makedirs(os.path.dirname(EXPIRING_WARNED_FILE) or ".", exist_ok=True)
            with open(EXPIRING_WARNED_FILE, "w", encoding="utf-8") as f:
                json.dump(warned, f, ensure_ascii=False, indent=0)

    def _left_text(self, seconds: float) -> str:
        """«23 ч», «2 ч 15 мин», «40 мин»: от 3 часов — только часы."""
        l10n = self.fixer.l10n
        hours, minutes = divmod(max(1, int(seconds // 60)), 60)
        if not hours:
            return l10n("left_minutes", minutes=minutes)
        if hours >= 3 or not minutes:
            return l10n("left_hours", hours=hours)
        return l10n("left_hours_minutes", hours=hours, minutes=minutes)

    async def check_expiring(self, now: datetime.datetime | None = None) -> list:
        """Один проход: лоты на витрине, которые снимут меньше чем через сутки, — по
        уведомлению на каждый (один раз на срок выставления). Возвращает, о каких сообщили."""
        account = self.fixer.account
        if account is None or not getattr(self.fixer, "playerok_connected", True):
            return []
        now = now or datetime.datetime.now(datetime.timezone.utc)
        items = await asyncio.to_thread(fetch_items, account, [ItemStatuses.APPROVED])
        warned = self._load_warned()
        # Помним только текущие сроки: лот подняли — срок новый, придёт и новое напоминание.
        current: dict[str, str] = {}
        due = []
        for item in items:
            until_iso = getattr(item, "status_expiration_date", None)
            until = _parse_dt(until_iso)
            if until is None or not getattr(item, "id", None):
                continue
            left = (until - now).total_seconds()
            if 0 < left <= EXPIRING_WINDOW:
                current[item.id] = until_iso
                if warned.get(item.id) != until_iso:
                    due.append((item, until, left))
            elif warned.get(item.id) == until_iso:
                current[item.id] = until_iso
        self._save_warned(current)
        notifier = self.fixer.notifier
        tz = seller_tz(self.fixer.settings)
        for item, until, left in due:
            logger.info("[витрина] Лот «{}» снимут через {:.0f} ч — напоминаю", item.name, left / 3600)
            if notifier is not None:
                with contextlib.suppress(Exception):
                    await notifier.notify_item_expiring_soon(
                        item, until.astimezone(tz).strftime("%d.%m.%Y в %H:%M"), self._left_text(left))
        return [item for item, _, _ in due]
