"""Витрина после продаж и истёкшие лоты (работает всегда, отдельного тумблера нет).

После оплаты (через несколько секунд, чтобы Playerok успел сделать проданную копию):

* склад автовыдачи этого лота пуст → уведомление «Склад пуст»; если у склада включено
  «🛑 Снять с продажи при пустом складе» — бот снимает с продажи все лоты этого склада
  (иначе с «Оставлять в продаже» их продолжат покупать без товара);
* привязки автовыдачи сверяются с витриной (новые названия и картинки лотов);
* на уведомление «Новая сделка» ставится реакция: ⚡ — лот остался на витрине,
  👎 — лота на витрине нет (нужно выставить заново или он снят из-за пустого склада).
  Playerok иногда выставляет лот заново позже (медленная копия, сбой связи) — поэтому при 👎
  витрина перепроверяется через 1, 3, 10 и 30 минут, и как только лот появился, реакция
  меняется на ⚡. Если сама проверка упала (нет связи), она повторяется (`CHECK_RETRIES`).

Раз в сутки бот смотрит сроки выставления лотов на витрине и ставит будильник ровно за сутки
до снятия. Будильник проверяет лот одним запросом (не подняли ли его) и присылает
«⏳ Лот скоро снимут с продажи» с кнопкой «⬆️ Обновить премиум» (через экран с ценой) —
один раз на каждый срок выставления.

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
import time

from loguru import logger

from playerokapi.common.enums import EventTypes, ItemDealDirections, ItemStatuses

from .. import stocks
from ..autodelivery_binding import normalize_name
from ..sales_stats import _parse_dt, seller_tz
from ..settings import STORAGE_DIR
from ..storefront import ACTIVE_STATUSES, fetch_items, status_name
from ..tg import reactions
from .base import BaseModule

#: Пауза после оплаты перед проверкой витрины.
CHECK_DELAY = 15.0
#: Проверка упала (нет связи) — сколько раз повторить и с какой паузой.
CHECK_RETRIES = 3
CHECK_RETRY_DELAY = 60.0
#: Лота нет на витрине (👎) — когда перепроверить (паузы между проверками, секунды):
#: через 1, 3, 10 и 30 минут после первой проверки.
RECHECK_DELAYS = (60.0, 120.0, 420.0, 1200.0)
#: Как часто проверять истёкшие лоты (и первая проверка — через минуту после старта).
EXPIRED_INTERVAL = 6 * 3600
EXPIRED_FIRST_DELAY = 60.0
EXPIRED_SEEN_FILE = os.path.join(STORAGE_DIR, "expired_seen.json")
#: Защита от «мусорного» ответа сервера (16.12.2026 сайт под деплоем вернул под запрос
#: EXPIRED лоты в чужих статусах, и бот разослал ложные «⌛ Лот снят»):
#: 1) уведомляем только лоты, чей фактический статус — EXPIRED;
#: 2) если снятых стало на `EXPIRED_JUMP_THRESHOLD` и больше, чем в прошлый раз, —
#:    seen-файл не трогаем и ждём второй подтверждающий проход.
EXPIRED_JUMP_THRESHOLD = 5
#: Как часто можно присылать «странный ответ сервера» по витрине, с.
EXPIRED_ANOMALY_REPEAT = 24 * 3600
#: Напоминание «снимут через сутки»: за сколько до снятия, как часто смотреть сроки, где помнить.
#: Сроки смотрятся раз в сутки; на каждый лот, который снимут до следующего просмотра + сутки,
#: ставится будильник ровно за `EXPIRING_LEAD` до снятия.
EXPIRING_LEAD = 24 * 3600
EXPIRING_SCAN_INTERVAL = 24 * 3600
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
        self.retry_delay = CHECK_RETRY_DELAY
        self.recheck_delays = RECHECK_DELAYS
        self._checked_deals: set[str] = set()
        #: Лоты с заведённым будильником «снимут через сутки»: id → срок выставления.
        self._scheduled: dict[str, str] = {}
        #: Снятые лоты «под подозрением» (резкий скачок) — ждём второго подтверждающего прохода.
        self._pending_expired: set[str] | None = None
        #: Когда в последний раз слали «странный ответ сервера» (time.time()).
        self._last_anomaly_at = 0.0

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
        for attempt in range(1, CHECK_RETRIES + 1):
            try:
                recheck = await self.check_after_sale(deal)
                break
            except Exception:
                if attempt == CHECK_RETRIES:
                    logger.exception("[витрина] Проверка после продажи упала (сделка {})", deal.id)
                    return
                logger.warning("[витрина] Проверка после продажи не удалась (сделка {}, попытка {}/{}) — "
                               "повтор через {:.0f} с", deal.id, attempt, CHECK_RETRIES, self.retry_delay)
                await asyncio.sleep(self.retry_delay)
        if recheck:
            await self._recheck_on_sale(deal)

    async def _recheck_on_sale(self, deal) -> None:
        """👎 → лот могли выставить позже: перепроверяем витрину, появился — меняем реакцию на ⚡."""
        name = getattr(getattr(deal, "item", None), "name", None)
        for pause in self.recheck_delays:
            await asyncio.sleep(pause)
            account = self.fixer.account
            if account is None:
                continue
            try:
                active = await asyncio.to_thread(fetch_items, account, ACTIVE_STATUSES)
                match = await asyncio.to_thread(stocks.resolve_delivery, self.fixer, deal, True)
            except Exception as exc:
                logger.debug("[витрина] Перепроверка витрины не удалась (сделка {}): {}", deal.id, exc)
                continue
            if _find_on_sale(active, match, name) is None:
                continue
            logger.info("[витрина] Лот сделки {} снова на витрине — реакция ⚡", deal.id)
            notifier = self.fixer.notifier
            if notifier is not None:
                with contextlib.suppress(Exception):
                    await notifier.react_deal(deal.id, reactions.ON_SALE)
            return

    async def check_after_sale(self, deal) -> bool:
        """Проверка витрины после продажи. True — лота на витрине нет, но и бот его не снимал:
        его могут выставить позже, витрину стоит перепроверить."""
        account = self.fixer.account
        notifier = self.fixer.notifier
        if account is None:
            return False
        name = getattr(getattr(deal, "item", None), "name", None)
        paused = False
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
        # Бот сам снял лот (пустой склад) — ждать его на витрине незачем.
        return on_sale is None and not paused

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
        # Уведомляем только про настоящий EXPIRED: сервер мог вернуть под этот фильтр лоты
        # в чужих статусах (мусорный ответ/деплой) — по ним «снят» слать нельзя.
        really = [item for item in expired if status_name(item) == "EXPIRED"]
        aliens = [item for item in expired if getattr(item, "id", None)
                  and status_name(item) != "EXPIRED"]
        current = {item.id for item in really if getattr(item, "id", None)}
        seen = self._load_seen()
        if seen is not None and len(current) - len(seen) >= EXPIRED_JUMP_THRESHOLD:
            # Резкий скачок снятых: seen-файл не трогаем (иначе не пришло бы уведомление,
            # если лот выставят и он истечёт снова) и ждём второго подтверждающего прохода.
            if self._pending_expired is not None and self._pending_expired == current:
                logger.info("[витрина] Скачок снятых ({} шт.) подтверждён вторым проходом", len(current))
            else:
                if self._pending_expired != current:
                    logger.warning("[витрина] Снятых стало {} вместо {} — жду второго прохода",
                                   len(current), len(seen))
                    notifier = self.fixer.notifier
                    if notifier is not None:
                        with contextlib.suppress(Exception):
                            await notifier.notify_warning(self.fixer.l10n(
                                "notif_expired_jump", old=len(seen), new=len(current)))
                self._pending_expired = current
                return []
        self._pending_expired = None
        # Запоминаем только то, что истёкло сейчас: лот, который выставили и он истёк снова,
        # придёт уведомлением ещё раз.
        self._save_seen(current)
        if seen is None:  # первый запуск — старые истёкшие не присылаем
            return []
        fresh = [item for item in really if item.id not in seen]
        alien_fresh = [item for item in aliens if item.id not in seen]
        notifier = self.fixer.notifier
        if alien_fresh and notifier is not None \
                and time.time() - self._last_anomaly_at >= EXPIRED_ANOMALY_REPEAT:
            self._last_anomaly_at = time.time()
            statuses = ", ".join(sorted({status_name(item) or "?" for item in alien_fresh}))
            logger.warning("[витрина] Под запрос EXPIRED пришло {} лотов в чужих статусах ({}) — "
                           "уведомления по ним не сланы", len(alien_fresh), statuses)
            with contextlib.suppress(Exception):
                await notifier.notify_warning(self.fixer.l10n(
                    "notif_showcase_anomaly", count=len(alien_fresh), statuses=statuses))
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
                logger.exception("[витрина] Просмотр сроков выставления упал")
            await asyncio.sleep(EXPIRING_SCAN_INTERVAL)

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

    def _spawn(self, coro) -> None:
        spawn = getattr(self.fixer, "spawn", None)
        if spawn is not None:
            spawn(coro)
        else:
            asyncio.ensure_future(coro)

    async def check_expiring(self, now: datetime.datetime | None = None) -> list:
        """Раз в сутки: сроки выставления лотов на витрине. На каждый лот, который снимут
        до следующего просмотра + сутки, — будильник за сутки до снятия (или сразу, если
        до снятия уже меньше суток). Возвращает лоты, для которых завели будильник."""
        account = self.fixer.account
        if account is None or not getattr(self.fixer, "playerok_connected", True):
            return []
        now = now or datetime.datetime.now(datetime.timezone.utc)
        items = await asyncio.to_thread(fetch_items, account, [ItemStatuses.APPROVED])
        warned = self._load_warned()
        # Старые отметки (срок уже прошёл) не нужны: лот выставят заново — будет новый срок.
        fresh = {item_id: iso for item_id, iso in warned.items()
                 if (_parse_dt(iso) or now) > now - datetime.timedelta(days=1)}
        if fresh != warned:
            self._save_warned(fresh)
        planned = []
        for item in items:
            until_iso = getattr(item, "status_expiration_date", None)
            until = _parse_dt(until_iso)
            if until is None or not getattr(item, "id", None):
                continue
            left = (until - now).total_seconds()
            if not 0 < left <= EXPIRING_LEAD + EXPIRING_SCAN_INTERVAL:
                continue
            if fresh.get(item.id) == until_iso or self._scheduled.get(item.id) == until_iso:
                continue
            delay = max(0.0, left - EXPIRING_LEAD)
            self._scheduled[item.id] = until_iso
            self._spawn(self._remind_later(item.id, until_iso, delay))
            planned.append(item)
            logger.info("[витрина] Лот «{}» снимут через {:.0f} ч — напомню через {:.0f} ч",
                        item.name, left / 3600, delay / 3600)
        return planned

    async def _remind_later(self, item_id: str, until_iso: str, delay: float) -> None:
        await asyncio.sleep(delay)
        try:
            await self.remind(item_id, until_iso)
        except Exception:
            logger.exception("[витрина] Напоминание о снятии лота {} не отправлено", item_id)

    async def remind(self, item_id: str, until_iso: str, now: datetime.datetime | None = None) -> bool:
        """Будильник сработал: проверяет лот одним запросом (вдруг его уже подняли или сняли)
        и присылает «⏳ Лот скоро снимут с продажи». Возвращает, отправлено ли."""
        self._scheduled.pop(item_id, None)
        account = self.fixer.account
        if account is None or not getattr(self.fixer, "playerok_connected", True):
            return False
        item = await asyncio.to_thread(account.get_item, item_id)
        status = getattr(getattr(item, "status", None), "name", None)
        current_iso = getattr(item, "status_expiration_date", None)
        if item is None or status != "APPROVED" or current_iso != until_iso:
            logger.info("[витрина] Лот {} уже поднят или снят — напоминание не нужно", item_id)
            return False
        warned = self._load_warned()
        if warned.get(item_id) == until_iso:
            return False
        warned[item_id] = until_iso
        self._save_warned(warned)
        now = now or datetime.datetime.now(datetime.timezone.utc)
        until = _parse_dt(until_iso)
        left = (until - now).total_seconds()
        if left <= 0:
            return False
        notifier = self.fixer.notifier
        if notifier is not None:
            tz = seller_tz(self.fixer.settings)
            await notifier.notify_item_expiring_soon(
                item, until.astimezone(tz).strftime("%d.%m.%Y в %H:%M"), self._left_text(left))
        return True
