"""Раздел «⏳ Сделки в работе» (главное меню, справа от «Чатов»): всё в одном сообщении.

* Список — неподтверждённые продажи и сделки со спором: сначала споры, затем остальные, внутри —
  в порядке появления (данные — `fixer.deals_in_work`, см. `fixer/deals_in_work.py`). По сделке:
  лот, раздел, покупатель и цена, дата оплаты, пометка «⚠️ Спор».
* «🔎 Найти по ID» — ID сделки (из уведомления) или ID чата (строка 🆔 карточки): ваше сообщение
  удаляется, карточка — в том же сообщении. Сделку вне раздела (уже подтверждена, завершена,
  возвращена) бот загружает с Playerok; у завершённой и возвращённой — только навигация.
* Карточка сделки — ряд 1: «✅ Подтвердить», «📦 Выдать», «↩️ Возврат»,
  ряд 2: «◀️ Назад» и «🏠 Главное меню». Reply на карточку отвечает в чат сделки (строка 🆔).
  Её же открывает «📋 Карточка сделки» под уведомлением «Проблема в сделке».
* «Подтвердить выдачу» — тот же запрос, что кнопка в «Новой сделке» (`updateDeal → SENT`),
  сразу, без промежуточного вопроса.
* «📦 Выдать со склада» отправляет покупателю одну позицию со склада автовыдачи этого лота
  (по нажатию — даже если тумблер автовыдачи выключен) и отмечает выдачу в журнале, чтобы
  товар не ушёл дважды. Нет склада, склад пуст или товар уже выдан — кнопка-заглушка
  отвечает всплывающим сообщением. Выдачу она не подтверждает — это отдельная кнопка.
* «📦 Выдать доп.» (вторым рядом, если у лота есть доп. склады) — одна позиция с доп. склада,
  каждый раз через экран подтверждения (при нескольких доп. складах — сначала выбор склада).
  В журнал выдач не пишется: выдача с доп. не мешает основной и может повторяться.
"""
from __future__ import annotations

import asyncio
import html
import re
import time
from contextlib import suppress

from aiogram import F, Router
from aiogram.dispatcher.event.bases import SkipHandler
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from loguru import logger

from playerokapi.autodelivery import AutoDeliveryManager, send_delivery
from playerokapi.common.enums import ItemDealDirections, ItemDealStatuses

from ... import stocks
from ...deals_in_work import FINAL_STATUSES, raw_status
from ...sales_stats import seller_tz
from .common import nav_row, paginate, pager_row, remember_panel, safe_edit, show_in_panel, with_error
from .deal_actions import _confirm_with_retry, _is_not_found
from .last_deals import SEPARATOR, _dates_for, _sections_for, format_deal_date

router = Router(name="deals_in_work")

#: Сделок на странице списка.
PER_PAGE = 8
#: Длина названия лота в кнопке.
BUTTON_NAME_LIMIT = 28
#: Последняя открытая страница списка (tg_user_id → страница) — для «↩️ К списку».
_last_page: dict[int, int] = {}


def menu_button_text(fixer) -> str:
    """Текст кнопки главного меню: с числом сделок, если они есть."""
    l10n = fixer.l10n
    tracker = getattr(fixer, "deals_in_work", None)
    count = tracker.count if tracker is not None else 0
    return l10n("dw_btn_count", count=count) if count else l10n("btn_deals_in_work")


def _item_name(deal) -> str:
    return getattr(getattr(deal, "item", None), "name", None) or "?"


def _price(deal) -> str:
    price = getattr(getattr(deal, "item", None), "price", None)
    return f"{price} ₽" if price is not None else "?"


def _buyer(deal) -> str:
    return getattr(getattr(deal, "user", None), "username", None) or "?"


def _button_text(index: int, deal) -> str:
    name = _item_name(deal)
    if len(name) > BUTTON_NAME_LIMIT:
        name = name[:BUTTON_NAME_LIMIT - 1].rstrip() + "…"
    mark = "⚠️ " if getattr(deal, "has_problem", False) else ""
    return f"{index}. {mark}{name}"


def build_list(l10n, deals: list, page: int, sections: dict | None = None,
               dates: dict | None = None, synced: bool = True) -> tuple[str, object]:
    """Текст и кнопки списка. `sections`/`dates` — id сделки → раздел / «дд.мм.гггг, чч:мм»."""
    sections = sections or {}
    dates = dates or {}
    page_deals, page, total_pages, start = paginate(deals, page, PER_PAGE)
    text = l10n("dw_title", count=len(deals))
    if not deals:
        text += "\n\n" + l10n("dw_empty" if synced else "dw_syncing")
    else:
        blocks = []
        for offset, deal in enumerate(page_deals):
            blocks.append(l10n(
                "dw_entry",
                n=start + offset + 1,
                item=html.escape(_item_name(deal)),
                section=html.escape(sections.get(deal.id) or "?"),
                buyer=html.escape(_buyer(deal)),
                price=html.escape(_price(deal)),
                date=html.escape(dates.get(deal.id) or "—"),
                problem=l10n("dw_problem") if getattr(deal, "has_problem", False) else "",
            ))
        text += f"\n{SEPARATOR}\n" + f"\n{SEPARATOR}\n".join(blocks)

    builder = InlineKeyboardBuilder()
    for offset, deal in enumerate(page_deals):
        builder.row(InlineKeyboardButton(text=_button_text(start + offset + 1, deal),
                                         callback_data=f"dw:o:{deal.id}"))
    pager = pager_row("dw:p", page, total_pages)
    if pager:
        builder.row(*pager)
    builder.row(InlineKeyboardButton(text=l10n("ld_btn_refresh"), callback_data=f"dw:r:{page}"),
                InlineKeyboardButton(text=l10n("dw_btn_find"), callback_data="dw:find"))
    builder.row(*nav_row(l10n))
    return text, builder.as_markup()


def build_card(l10n, deal, *, section: str | None, date: str | None, chat_id: str | None,
               sent: bool, give_state: str, done: bool = False, refunded: bool = False,
               extra: bool = False) -> tuple[str, object]:
    """Карточка сделки.

    `give_state` — состояние кнопки «Выдать со склада»: ``ready`` / ``none`` (склада нет) /
    ``empty`` (склад пуст) / ``given`` (уже выдано). `extra` — у лота есть доп. склады
    (кнопка «📦 Выдать доп.»). `done` — выдача только что подтверждена,
    сделки в работе больше нет: остаётся только навигация. `refunded` — только что оформлен
    возврат (тоже только навигация).
    """
    status = raw_status(deal)
    closed = status in FINAL_STATUSES  # найдена поиском, уже завершена или возвращена
    if status == "ROLLED_BACK":
        refunded = True
    done = done or refunded or closed
    problem = bool(getattr(deal, "has_problem", False))
    state = ""
    if problem:
        state += "\n" + l10n("dw_card_problem")
    if sent and problem and not done:
        state += "\n" + l10n("dw_card_sent")
    if refunded:
        title = "dw_card_refunded_title"
    elif closed:
        title = "dw_card_closed_title"
    else:
        title = "dw_card_done_title" if done else "dw_card_title"
    text = l10n(title) + "\n" + SEPARATOR + "\n" + l10n(
        "dw_card",
        item=html.escape(_item_name(deal)),
        section=html.escape(section or "?"),
        buyer=html.escape(_buyer(deal)),
        price=html.escape(_price(deal)),
        date=html.escape(date or "—"),
        chat_id=html.escape(chat_id or "—"),
    ) + state

    builder = InlineKeyboardBuilder()
    if not done:
        confirm = (InlineKeyboardButton(text=l10n("dw_btn_confirmed"), callback_data=f"dw:sent:{deal.id}")
                   if sent else
                   InlineKeyboardButton(text=l10n("dw_btn_confirm"), callback_data=f"dw:ok:{deal.id}"))
        give_text = l10n("dw_btn_given") if give_state == "given" else l10n("dw_btn_give")
        builder.row(confirm, InlineKeyboardButton(text=give_text, callback_data=f"dw:give:{deal.id}"),
                    InlineKeyboardButton(text=l10n("dw_btn_refund"), callback_data=f"dw:rb:{deal.id}"))
        if extra:
            builder.row(InlineKeyboardButton(text=l10n("deal_btn_extra"), callback_data=f"dw:x:{deal.id}"))
    builder.row(*nav_row(l10n, "dw:back"))
    return text, builder.as_markup()


# ----------------------------------------------------------------------
# Выдача со склада
# ----------------------------------------------------------------------

def give_state(fixer, deal, force: bool = False) -> str:
    """Можно ли выдать товар со склада: ready / none / empty / given.

    `force` — выдать ещё раз по прерванной выдаче (журнал «reserved»/«doubtful»)."""
    manager = getattr(fixer, "autodelivery_manager", None)
    if manager is None:
        return "none"
    stock = stocks.stock_for_deal(fixer, deal)
    if stock is None:
        return "none"
    ledger = getattr(manager, "ledger", None)
    if ledger is not None:
        state = ledger.get_state(deal.id)
        if state == "sent" or (state in ("reserved", "doubtful") and not force):
            return "given"
    with suppress(Exception):
        if stocks.size(fixer, stock) <= 0:
            return "empty"
    return "ready"


def deliver_from_stock(fixer, deal, chat_id: str, force: bool = False) -> tuple[str, str | None]:
    """Забирает позицию со склада и шлёт покупателю. Возвращает (итог, ошибка).

    Итог: ``ok`` / ``none`` / ``empty`` / ``given`` / ``failed`` / ``doubtful`` (Playerok не ответил,
    чат проверить не удалось — позиция закреплена за сделкой). Синхронно — звать из потока.
    """
    stocks.resolve_delivery(fixer, deal, fetch=True)
    state = give_state(fixer, deal, force)
    if state != "ready":
        return state, None
    manager = fixer.autodelivery_manager
    stock = stocks.stock_for_deal(fixer, deal)
    name = _item_name(deal)
    # Мимо тумблера автовыдачи: вы нажали кнопку сами.
    value = AutoDeliveryManager.reserve(manager, stock)
    if value is None:
        return "empty", None
    ledger = getattr(manager, "ledger", None)
    if ledger is not None:
        ledger.mark_reserved(deal.id, name, stock, value)
    result, error = send_delivery(fixer.account, chat_id, manager.format_delivery_text(value))
    if result == "doubtful":
        logger.warning("[в работе] Выдача по сделке {} под вопросом — позиция закреплена за сделкой", deal.id)
        if ledger is not None:
            ledger.mark_doubtful(deal.id)
        with suppress(Exception):
            manager.note_result(deal.id, "doubtful", error)
        return "doubtful", error
    if result != "sent":
        logger.warning("[в работе] Товар по сделке {} не отправлен — возвращаю на склад: {}", deal.id, error)
        try:
            manager.restore(stock, value)
            if ledger is not None:
                ledger.mark_restored(deal.id)
        except Exception:
            logger.error("[в работе] Не удалось вернуть товар на склад {!r}", stock)
        return "failed", error
    if ledger is not None:
        ledger.mark_sent(deal.id)
    with suppress(Exception):
        manager.note_result(deal.id, "sent")
    logger.info("[в работе] Товар со склада {!r} выдан вручную (сделка {})", stock, deal.id)
    return "ok", None


def deliver_extra(fixer, deal, chat_id: str, stock: str) -> tuple[str, str | None]:
    """Одна позиция с доп. склада `stock` покупателю. Возвращает (итог, ошибка).

    Итог: ``ok`` / ``none`` (склад больше не доп. у этого лота) / ``empty`` / ``failed`` (позиция
    вернулась на склад) / ``doubtful`` (Playerok не ответил — позиция снята со склада, её текст
    в логе). Журнал выдач не трогается. Синхронно — звать из потока.
    """
    manager = getattr(fixer, "autodelivery_manager", None)
    if manager is None or stock not in stocks.extra_stocks_for_deal(fixer, deal, fetch=True):
        return "none", None
    # Мимо тумблера автовыдачи: вы нажали кнопку сами.
    value = AutoDeliveryManager.reserve(manager, stock)
    if value is None:
        return "empty", None
    result, error = send_delivery(fixer.account, chat_id, manager.format_delivery_text(value))
    if result == "doubtful":
        logger.warning("[доп. склад] Выдача по сделке {} под вопросом — позиция снята со склада {!r}: {!r}",
                       deal.id, stock, value)
        return "doubtful", error
    if result != "sent":
        logger.warning("[доп. склад] Товар по сделке {} не отправлен — возвращаю на склад {!r}: {}",
                       deal.id, stock, error)
        try:
            manager.restore(stock, value)
        except Exception:
            logger.error("[доп. склад] Не удалось вернуть товар на склад {!r}: {!r}", stock, value)
        return "failed", error
    logger.info("[доп. склад] Товар со склада {!r} выдан вручную (сделка {})", stock, deal.id)
    return "ok", None


def extra_result_text(l10n, result: str, error: str | None, stock: str) -> str:
    """Всплывающее сообщение по итогу выдачи с доп. склада."""
    if result in ("failed", "doubtful"):
        return l10n("dx_" + result, error=(error or "?")[:100])
    return l10n("dx_" + result, stock=stock)


# ----------------------------------------------------------------------
# Хендлеры
# ----------------------------------------------------------------------

async def _answer(query: CallbackQuery, text: str | None = None, alert: bool = False) -> None:
    with suppress(Exception):
        await query.answer(text, show_alert=alert)


async def _dates(fixer, deals) -> dict[str, str]:
    tz = seller_tz(fixer.settings)
    try:
        isos = await _dates_for(fixer, deals)
    except Exception as exc:
        logger.debug("[в работе] Даты сделок не загрузились: {}", exc)
        return {}
    return {deal_id: format_deal_date(iso, tz) for deal_id, iso in isos.items()}


async def show_list(query: CallbackQuery, fixer, page: int) -> None:
    l10n = fixer.l10n
    tracker = fixer.deals_in_work
    _last_page[query.from_user.id] = page
    deals = tracker.listed()
    page_deals = paginate(deals, page, PER_PAGE)[0]
    sections = await _sections_for(fixer, page_deals) if page_deals else {}
    dates = await _dates(fixer, page_deals) if page_deals else {}
    text, markup = build_list(l10n, deals, page, sections, dates, synced=tracker.synced)
    await safe_edit(query.message, text, markup)


async def card_view(fixer, deal, *, done: bool = False, refunded: bool = False) -> tuple[str, object]:
    tracker = fixer.deals_in_work
    with suppress(Exception):
        await asyncio.to_thread(stocks.resolve_delivery, fixer, deal, True)
    notifier = getattr(fixer, "notifier", None)
    section = (await _sections_for(fixer, [deal])).get(deal.id)
    date = (await _dates(fixer, [deal])).get(deal.id)
    chat_id = None
    if notifier is not None:
        with suppress(Exception):
            chat_id = await notifier._resolve_deal_chat_id(deal)
    if chat_id is None:
        chat_id = getattr(getattr(deal, "chat", None), "id", None)
    if tracker.get(deal.id) is not None:
        sent = tracker.is_sent(deal.id)
    else:
        sent = raw_status(deal) not in (None, "PAID")
    extra = False
    with suppress(Exception):
        extra = bool(stocks.extra_stocks_for_deal(fixer, deal))
    return build_card(fixer.l10n, deal, section=section, date=date, chat_id=chat_id, sent=sent,
                      give_state=give_state(fixer, deal), done=done, refunded=refunded, extra=extra)


async def show_card(query: CallbackQuery, fixer, deal, *, done: bool = False, refunded: bool = False) -> None:
    await safe_edit(query.message, *await card_view(fixer, deal, done=done, refunded=refunded))


# ----------------------------------------------------------------------
# Сделки вне раздела (найдены поиском или открыты из уведомления о споре)
# ----------------------------------------------------------------------

#: id сделки → сделка, которой нет в разделе (уже подтверждена без спора, завершена…).
_extra: dict[str, object] = {}
EXTRA_LIMIT = 50
UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.IGNORECASE)
#: Сколько ждать ID в поиске; потом сообщения снова обычные.
WAIT_SECONDS = 10 * 60


class DwSearch(StatesGroup):
    deal_id = State()


def _remember_extra(deal) -> None:
    _extra.pop(deal.id, None)
    _extra[deal.id] = deal
    while len(_extra) > EXTRA_LIMIT:
        _extra.pop(next(iter(_extra)))


def _deal(fixer, deal_id: str):
    """Сделка по ID: из раздела, иначе из найденных поиском."""
    return fixer.deals_in_work.get(deal_id) or _extra.get(deal_id)


async def lookup_deal(fixer, wanted: str):
    """Сделка по ID сделки или чата: сначала в разделе, затем у Playerok.

    Возвращает (сделка, ключ ошибки или None)."""
    deal = fixer.deals_in_work.find(wanted)
    if deal is not None:
        return deal, None
    if wanted in _extra:
        return _extra[wanted], None
    if fixer.account is None:
        return None, "dw_offline"
    try:
        deal = await asyncio.to_thread(fixer.account.get_deal, wanted)
    except Exception as exc:
        logger.info("[в работе] Сделка {} не найдена: {}", wanted, exc)
        deal = None
    if deal is None or not getattr(deal, "id", None):
        return None, "dw_find_not_found"
    direction = getattr(deal, "direction", None)
    if direction is not None and direction != ItemDealDirections.OUT:
        return None, "dw_find_purchase"
    _remember_extra(deal)
    return deal, None


def _offline(fixer) -> bool:
    return fixer.account is None or not fixer.playerok_connected


@router.callback_query(F.data == "dw")
@router.callback_query(F.data.regexp(r"^dw:(p|r):\d+$"))
async def cb_list(query: CallbackQuery, fixer, state: FSMContext) -> None:
    await state.clear()
    if _offline(fixer):
        await _answer(query, fixer.l10n("dw_offline"), alert=True)
        return
    await _answer(query)
    parts = query.data.split(":")
    page = int(parts[2]) if len(parts) == 3 else 0
    if len(parts) == 3 and parts[1] == "r":
        await fixer.deals_in_work.resync(fixer)
    await show_list(query, fixer, page)


@router.callback_query(F.data == "dw:back")
async def cb_back(query: CallbackQuery, fixer, state: FSMContext) -> None:
    await state.clear()
    await _answer(query)
    await show_list(query, fixer, _last_page.get(query.from_user.id, 0))


@router.callback_query(F.data.startswith("dw:o:"))
async def cb_open(query: CallbackQuery, fixer) -> None:
    deal = _deal(fixer, query.data.split(":", 2)[2])
    if deal is None:
        await _answer(query, fixer.l10n("dw_gone"), alert=True)
        await show_list(query, fixer, _last_page.get(query.from_user.id, 0))
        return
    await _answer(query)
    await show_card(query, fixer, deal)


@router.callback_query(F.data.startswith("dw:sent:"))
async def cb_already_sent(query: CallbackQuery, fixer) -> None:
    await _answer(query, fixer.l10n("dw_already_sent"), alert=True)


@router.callback_query(F.data.startswith("dw:ok:"))
async def cb_confirm(query: CallbackQuery, fixer) -> None:
    l10n = fixer.l10n
    tracker = fixer.deals_in_work
    deal_id = query.data.split(":", 2)[2]
    deal = _deal(fixer, deal_id)
    if _offline(fixer):
        await _answer(query, l10n("deal_confirm_offline"), alert=True)
        return
    if deal is None:
        await _answer(query, l10n("dw_gone"), alert=True)
        await show_list(query, fixer, _last_page.get(query.from_user.id, 0))
        return
    try:
        await _confirm_with_retry(fixer, deal_id)
    except Exception as exc:
        if _is_not_found(exc):
            await _answer(query, l10n("deal_confirm_not_ready"), alert=True)
            return
        logger.exception("[в работе] Не удалось подтвердить выдачу по сделке {}", deal_id)
        reason = str(exc).strip() or type(exc).__name__
        await _answer(query, l10n("deal_confirm_failed", error=reason[:150]), alert=True)
        return
    logger.info("[в работе] Выдача по сделке {} подтверждена из раздела", deal_id)
    tracker.mark_sent(deal_id)
    await _answer(query, l10n("deal_confirm_ok"), alert=True)
    # Остался в разделе (спор) — обычная карточка, иначе — «✅ Выдача подтверждена».
    await show_card(query, fixer, deal, done=tracker.get(deal_id) is None)


@router.callback_query(F.data.startswith("dw:give:"))
async def cb_give(query: CallbackQuery, fixer) -> None:
    l10n = fixer.l10n
    deal = _deal(fixer, query.data.split(":", 2)[2])
    if deal is None:
        await _answer(query, l10n("dw_gone"), alert=True)
        await show_list(query, fixer, _last_page.get(query.from_user.id, 0))
        return
    state = give_state(fixer, deal)
    if state != "ready":
        await _answer(query, l10n("dw_give_" + state), alert=True)
        return
    if _offline(fixer):
        await _answer(query, l10n("deal_confirm_offline"), alert=True)
        return
    chat_id = None
    notifier = getattr(fixer, "notifier", None)
    with suppress(Exception):
        chat_id = (await notifier._resolve_deal_chat_id(deal) if notifier is not None
                   else getattr(getattr(deal, "chat", None), "id", None))
    if not chat_id:
        await _answer(query, l10n("dw_give_no_chat"), alert=True)
        return
    result, error = await asyncio.to_thread(deliver_from_stock, fixer, deal, chat_id)
    if result == "doubtful":
        from .autodelivery import _notify_doubtful
        await _answer(query, l10n("dw_give_doubtful"), alert=True)
        await _notify_doubtful(fixer, deal.id, error)
        await show_card(query, fixer, deal)
        return
    if result == "failed":
        await _answer(query, l10n("dw_give_failed", error=(error or "?")[:150]), alert=True)
        return
    await _answer(query, l10n("dw_give_" + result), alert=True)
    await show_card(query, fixer, deal)


# ----------------------------------------------------------------------
# Выдача с доп. склада (общие экраны — и для «Новой сделки», см. deal_actions.py)
# ----------------------------------------------------------------------

def stock_number(fixer, stock: str) -> int:
    names = list(fixer.autodelivery_config.stocks)
    return names.index(stock) if stock in names else -1


def stock_at(fixer, index: int) -> str | None:
    names = list(fixer.autodelivery_config.stocks)
    return names[index] if 0 <= index < len(names) else None


def extra_stock_label(fixer, stock: str) -> str:
    """«Склад 2 (Бонус) · 3 шт.» — для кнопок и экрана подтверждения."""
    label = fixer.l10n("ad_stock_label", number=stock_number(fixer, stock) + 1, name=stock)
    return f"{label} · {stocks.left_text(fixer, stock)}"


def extra_choose_block(fixer) -> str:
    return fixer.l10n("dx_choose")


def extra_confirm_block(fixer, stock: str) -> str:
    return fixer.l10n("dx_confirm", stock=html.escape(extra_stock_label(fixer, stock)))


def extra_choose_buttons(fixer, extras: list[str], prefix: str) -> list[list[InlineKeyboardButton]]:
    """По кнопке на доп. склад: `{prefix}:{номер склада}`."""
    return [[InlineKeyboardButton(text=extra_stock_label(fixer, name),
                                  callback_data=f"{prefix}:{stock_number(fixer, name)}")]
            for name in extras]


def build_extra_screen(fixer, deal, stock: str | None, extras: list[str]) -> tuple[str, object]:
    """Карточка сделки → «📦 Выдать доп.»: выбор доп. склада (если их несколько) или подтверждение."""
    l10n = fixer.l10n
    head = l10n("dx_title", item=html.escape(_item_name(deal)), buyer=html.escape(_buyer(deal)))
    builder = InlineKeyboardBuilder()
    if stock is None:
        text = head + "\n" + SEPARATOR + "\n" + extra_choose_block(fixer)
        for row in extra_choose_buttons(fixer, extras, f"dw:xs:{deal.id}"):
            builder.row(*row)
        builder.row(InlineKeyboardButton(text=l10n("btn_cancel"), callback_data=f"dw:o:{deal.id}"))
    else:
        text = head + "\n" + SEPARATOR + "\n" + extra_confirm_block(fixer, stock)
        builder.row(InlineKeyboardButton(text=l10n("dx_btn_yes"),
                                         callback_data=f"dw:xok:{deal.id}:{stock_number(fixer, stock)}"),
                    InlineKeyboardButton(text=l10n("btn_cancel"), callback_data=f"dw:o:{deal.id}"))
    return text, builder.as_markup()


async def _deal_chat_id(fixer, deal) -> str | None:
    notifier = getattr(fixer, "notifier", None)
    with suppress(Exception):
        if notifier is not None:
            return await notifier._resolve_deal_chat_id(deal)
    return getattr(getattr(deal, "chat", None), "id", None)


@router.callback_query(F.data.startswith("dw:x:") | F.data.startswith("dw:xs:"))
async def cb_extra(query: CallbackQuery, fixer) -> None:
    """«📦 Выдать доп.»: выбор склада (если доп. складов несколько) → подтверждение."""
    l10n = fixer.l10n
    parts = query.data.split(":")
    deal = _deal(fixer, parts[2])
    if deal is None:
        await _answer(query, l10n("dw_gone"), alert=True)
        await show_list(query, fixer, _last_page.get(query.from_user.id, 0))
        return
    extras = await asyncio.to_thread(stocks.extra_stocks_for_deal, fixer, deal, True)
    if not extras:
        await _answer(query, l10n("dx_none"), alert=True)
        await show_card(query, fixer, deal)
        return
    stock = None
    if parts[1] == "xs":
        stock = stock_at(fixer, _to_int(parts[3]) if len(parts) > 3 else -1)
        if stock not in extras:
            stock = None
    elif len(extras) == 1:
        stock = extras[0]
    await _answer(query)
    await safe_edit(query.message, *build_extra_screen(fixer, deal, stock, extras))


@router.callback_query(F.data.startswith("dw:xok:"))
async def cb_extra_ok(query: CallbackQuery, fixer) -> None:
    l10n = fixer.l10n
    parts = query.data.split(":")
    deal = _deal(fixer, parts[2])
    if deal is None:
        await _answer(query, l10n("dw_gone"), alert=True)
        await show_list(query, fixer, _last_page.get(query.from_user.id, 0))
        return
    if _offline(fixer):
        await _answer(query, l10n("deal_confirm_offline"), alert=True)
        return
    stock = stock_at(fixer, _to_int(parts[3]) if len(parts) > 3 else -1)
    chat_id = await _deal_chat_id(fixer, deal)
    if not chat_id:
        await _answer(query, l10n("dw_give_no_chat"), alert=True)
        return
    result, error = ("none", None) if stock is None else await asyncio.to_thread(
        deliver_extra, fixer, deal, chat_id, stock)
    await _answer(query, extra_result_text(l10n, result, error, stock or "?"), alert=True)
    await show_card(query, fixer, deal)


def _to_int(value: str) -> int:
    try:
        return int(value)
    except ValueError:
        return -1


# ----------------------------------------------------------------------
# Возврат
# ----------------------------------------------------------------------

def build_refund_confirm(l10n, deal, error: str | None = None) -> tuple[str, object]:
    """Экран «Вернуть деньги покупателю?»: возврат необратим — только по отдельному «✅ Вернуть»."""
    text = l10n("dw_refund_confirm", item=html.escape(_item_name(deal)), buyer=html.escape(_buyer(deal)),
                price=html.escape(_price(deal)))
    if error:
        text = with_error(error, text)
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text=l10n("dw_btn_refund_yes"), callback_data=f"dw:rbok:{deal.id}"),
                InlineKeyboardButton(text=l10n("btn_cancel"), callback_data=f"dw:o:{deal.id}"))
    return text, builder.as_markup()


@router.callback_query(F.data.startswith("dw:rb:"))
async def cb_refund(query: CallbackQuery, fixer) -> None:
    deal = _deal(fixer, query.data.split(":", 2)[2])
    if deal is None:
        await _answer(query, fixer.l10n("dw_gone"), alert=True)
        await show_list(query, fixer, _last_page.get(query.from_user.id, 0))
        return
    await _answer(query)
    await safe_edit(query.message, *build_refund_confirm(fixer.l10n, deal))


@router.callback_query(F.data.startswith("dw:rbok:"))
async def cb_refund_ok(query: CallbackQuery, fixer) -> None:
    l10n = fixer.l10n
    tracker = fixer.deals_in_work
    deal_id = query.data.split(":", 2)[2]
    deal = _deal(fixer, deal_id)
    if deal is None:
        await _answer(query, l10n("dw_gone"), alert=True)
        await show_list(query, fixer, _last_page.get(query.from_user.id, 0))
        return
    if _offline(fixer):
        await _answer(query, l10n("deal_confirm_offline"), alert=True)
        return
    await _answer(query)
    try:
        await asyncio.to_thread(fixer.account.update_deal, deal_id, ItemDealStatuses.ROLLED_BACK)
    except Exception as exc:
        logger.warning("[в работе] Возврат по сделке {} не оформлен: {}", deal_id, exc)
        reason = html.escape((str(exc).strip() or type(exc).__name__)[:200])
        await safe_edit(query.message, *build_refund_confirm(l10n, deal, l10n("dw_refund_failed", error=reason)))
        return
    logger.info("[в работе] Возврат по сделке {} оформлен из бота", deal_id)
    tracker.mark_rolled_back(deal_id)
    _extra.pop(deal_id, None)
    await show_card(query, fixer, deal, refunded=True)


# ----------------------------------------------------------------------
# Поиск по ID и карточка из уведомления о споре
# ----------------------------------------------------------------------

def _find_prompt(l10n) -> tuple[str, object]:
    markup = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=l10n("btn_cancel"), callback_data="dw:back")]])
    return l10n("dw_find_prompt"), markup


@router.callback_query(F.data == "dw:find")
async def cb_find(query: CallbackQuery, fixer, state: FSMContext) -> None:
    if _offline(fixer):
        await _answer(query, fixer.l10n("dw_offline"), alert=True)
        return
    await state.set_state(DwSearch.deal_id)
    await state.update_data(since=time.time())
    await remember_panel(state, query.message)
    await _answer(query)
    await safe_edit(query.message, *_find_prompt(fixer.l10n))


@router.message(StateFilter(DwSearch.deal_id), F.text)
async def on_find_id(message: Message, state: FSMContext, fixer) -> None:
    l10n = fixer.l10n
    data = await state.get_data()
    # Reply на уведомление или давно забытое ожидание — не поиск: отпускаем дальше.
    if message.reply_to_message is not None or time.time() - data.get("since", 0) > WAIT_SECONDS:
        await state.clear()
        raise SkipHandler()
    found = UUID_RE.search(message.text or "")
    if found is None:
        text, markup = _find_prompt(l10n)
        await show_in_panel(message, state, with_error(l10n("dw_find_bad"), text), markup)
        return
    deal, error = await lookup_deal(fixer, found.group(0).lower())
    if deal is None:
        text, markup = _find_prompt(l10n)
        await show_in_panel(message, state, with_error(l10n(error), text), markup)
        return
    logger.info("[в работе] Найдена сделка {} (поиск по ID)", deal.id)
    await show_in_panel(message, state, *await card_view(fixer, deal))
    await state.clear()


@router.callback_query(F.data.startswith("dw:n:"))
async def cb_from_notification(query: CallbackQuery, fixer) -> None:
    """«📋 Карточка сделки» под уведомлением о споре: карточка — в том же сообщении."""
    if _offline(fixer):
        await _answer(query, fixer.l10n("dw_offline"), alert=True)
        return
    deal, error = await lookup_deal(fixer, query.data.split(":", 2)[2])
    if deal is None:
        await _answer(query, fixer.l10n(error), alert=True)
        return
    await _answer(query)
    await show_card(query, fixer, deal)
