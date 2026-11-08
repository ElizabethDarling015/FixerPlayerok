"""Кнопки под уведомлением «Новая сделка»: «Подтвердить выдачу» и «Свернуть».

* «Свернуть» — уведомление сжимается до 5 строк (раздел, лот, покупатель, цена, 🆔),
  картинка лота остаётся, reply на сообщение по-прежнему отвечает в чат (по строке 🆔).
* «Подтвердить выдачу» — на Playerok сделка переводится в статус «отправлено»
  (тот же запрос `updateDeal → SENT`, что делает кнопка на сайте), затем алерт
  и то же сворачивание. При ошибке — алерт с причиной, кнопки остаются.

* «📦 Выдать доп.» (третьей в ряду — только если у лота есть доп. склад) — одна позиция
  с доп. склада. Всё в этом же сообщении: при нескольких доп. складах — выбор склада, затем
  подтверждение «✅ Выдать» / «↩️ Назад»; после выдачи (или «Назад») — снова уведомление
  с прежними кнопками. Подтверждение — каждый раз.

«Подтвердить» и «Свернуть» убирают все кнопки. Всё нужное — в самой кнопке (ID сделки) и в тексте
уведомления, поэтому кнопки работают и после перезапуска бота.
"""
from __future__ import annotations

import asyncio
import html
from contextlib import suppress

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, LinkPreviewOptions
from loguru import logger

from playerokapi.common.enums import ItemDealStatuses
from playerokapi.common.exceptions import RequestPlayerokError

router = Router(name="deal_actions")

#: Паузы (сек.) перед повторами «Подтвердить выдачу», если Playerok ответил 404: сразу после
#: появления сделки он несколько секунд не находит её для изменения, потом — находит.
NOT_FOUND_RETRY_DELAYS = (3, 5)

#: Строка уведомления → поле свёрнутого вида (по эмодзи в начале строки — не зависит от языка).
_FIELDS = {"📂": "section", "🎁": "item", "👤": "buyer", "💰": "price", "🆔": "chat_id"}


def parse_deal_notification(text: str) -> dict[str, str]:
    """Достаёт значения полей из текста уведомления «Новая сделка» (как его отдаёт Telegram)."""
    values: dict[str, str] = {}
    for line in (text or "").splitlines():
        line = line.strip().lstrip("​")
        for emoji, field in _FIELDS.items():
            if field in values or not line.startswith(emoji):
                continue
            rest = line[len(emoji):].strip()
            if field != "chat_id":
                # «Раздел: X» → «X»; у 🆔 подписи нет.
                rest = rest.split(":", 1)[1].strip() if ":" in rest else rest
            values[field] = rest
    return values


def build_collapsed_text(l10n, text: str) -> str:
    v = parse_deal_notification(text)
    return l10n(
        "notif_new_deal_short",
        section=html.escape(v.get("section", "?")),
        item=html.escape(v.get("item", "?")),
        buyer=html.escape(v.get("buyer", "?")),
        price=html.escape(v.get("price", "?")),
        chat_id=html.escape(v.get("chat_id", "—")),
    )


async def _answer(query: CallbackQuery, text: str | None = None, alert: bool = False) -> None:
    with suppress(Exception):
        await query.answer(text, show_alert=alert)


def _close_only(message):
    """Ряд с «Закрыть» из клавиатуры сообщения (есть только у тестовых образцов), иначе None."""
    markup = getattr(message, "reply_markup", None)
    for row in (getattr(markup, "inline_keyboard", None) or []):
        if any(getattr(button, "callback_data", None) == "close" for button in row):
            return InlineKeyboardMarkup(inline_keyboard=[list(row)])
    return None


async def collapse(query: CallbackQuery, fixer) -> None:
    """Сжимает уведомление и убирает кнопки (картинка, если была, остаётся)."""
    message = query.message
    # Совсем старое/удалённое сообщение Telegram отдаёт как InaccessibleMessage — без текста.
    if message is None or not hasattr(message, "caption"):
        return
    source = message.caption if message.caption is not None else (message.text or "")
    short = build_collapsed_text(fixer.l10n, source)
    # У тестового образца была «❌ Закрыть» — после сворачивания оставляем только её.
    keep = _close_only(message)
    try:
        if message.photo or message.caption is not None:
            await message.edit_caption(caption=short, reply_markup=keep)
        else:
            await message.edit_text(short, reply_markup=keep,
                                    link_preview_options=LinkPreviewOptions(is_disabled=True))
    except TelegramBadRequest as exc:
        # Уже свёрнуто (повторное нажатие) — не ошибка.
        logger.debug("[deal] сворачивание не выполнено: {}", exc)


@router.callback_query(F.data == "dl:min")
async def cb_collapse(query: CallbackQuery, fixer) -> None:
    await collapse(query, fixer)
    await _answer(query)


# ----------------------------------------------------------------------
# «📦 Выдать доп.»
# ----------------------------------------------------------------------

#: Разделитель уведомлений; блок выдачи с доп. дописывается после него и начинается с 📦.
SEPARATOR = "━━━━━━━━━━━━━━━━━━━"
_EXTRA_MARK = f"\n{SEPARATOR}\n📦"
TEST_DEAL = "test"


def _message_html(message) -> str:
    if message is None or not hasattr(message, "caption"):
        return ""
    return message.html_text if (message.caption or message.text) else ""


def strip_extra_block(text: str) -> str:
    """Текст уведомления без дописанного блока «Выдать с доп. склада»."""
    index = text.find(_EXTRA_MARK)
    return text[:index] if index >= 0 else text


async def _edit(message, text: str, markup) -> None:
    try:
        if message.photo or message.caption is not None:
            await message.edit_caption(caption=text, reply_markup=markup)
        else:
            await message.edit_text(text, reply_markup=markup,
                                    link_preview_options=LinkPreviewOptions(is_disabled=True))
    except TelegramBadRequest as exc:
        logger.debug("[deal] уведомление не изменено: {}", exc)


def _with_close(markup: InlineKeyboardMarkup, close) -> InlineKeyboardMarkup:
    rows = [list(row) for row in markup.inline_keyboard]
    if close is not None:
        rows.extend(list(row) for row in close.inline_keyboard)
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def _show_extra_step(query: CallbackQuery, fixer, deal_id: str, block: str, rows) -> None:
    """Уведомление + блок выбора/подтверждения; «❌ Закрыть» образца остаётся последним рядом."""
    message = query.message
    close = _close_only(message)
    text = strip_extra_block(_message_html(message)) + _EXTRA_MARK[:-1] + block
    markup = _with_close(InlineKeyboardMarkup(inline_keyboard=rows), close)
    await _edit(message, text, markup)


async def restore_new_deal(query: CallbackQuery, fixer, deal_id: str, extra: bool = True) -> None:
    """Обратно к уведомлению «Новая сделка» с его кнопками (`extra=False` — доп. складов у лота
    больше нет, «📦 Выдать доп.» не возвращается)."""
    from ..notifications import new_deal_keyboard

    message = query.message
    if message is None or not hasattr(message, "caption"):
        return
    close = _close_only(message)
    test = deal_id == TEST_DEAL
    markup = new_deal_keyboard(fixer.l10n, deal_id, extra=extra, test=test)
    await _edit(message, strip_extra_block(_message_html(message)), _with_close(markup, close))


def _back_button(l10n, deal_id: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=l10n("dx_btn_back"), callback_data=f"dl:xb:{deal_id}")


async def _load_deal_extras(query: CallbackQuery, fixer, deal_id: str):
    """(сделка, доп. склады) — или (None, None), если уже показан алерт."""
    from ... import stocks

    l10n = fixer.l10n
    if fixer.account is None or not getattr(fixer, "playerok_connected", True):
        await _answer(query, l10n("deal_confirm_offline"), alert=True)
        return None, None
    try:
        deal = await asyncio.to_thread(fixer.account.get_deal, deal_id)
        extras = await asyncio.to_thread(stocks.extra_stocks_for_deal, fixer, deal, True)
    except Exception as exc:
        logger.warning("[deal] Сделка {} для выдачи с доп. не загрузилась: {}", deal_id, exc)
        await _answer(query, l10n("dw_give_failed", error=str(exc)[:150]), alert=True)
        return None, None
    if not extras:
        await _answer(query, l10n("dx_none"), alert=True)
        await restore_new_deal(query, fixer, deal_id, extra=False)
        return None, None
    return deal, extras


@router.callback_query(F.data.startswith("dl:x:") | F.data.startswith("dl:xs:"))
async def cb_extra(query: CallbackQuery, fixer) -> None:
    """«📦 Выдать доп.» → выбор доп. склада (если их несколько) → подтверждение."""
    from .deals_in_work import (extra_choose_block, extra_choose_buttons, extra_confirm_block,
                                stock_at, stock_number)

    l10n = fixer.l10n
    parts = query.data.split(":")
    deal_id = parts[2]
    if deal_id == TEST_DEAL:
        # Образец: склад-пример, ничего не загружается и не отправляется.
        block = l10n("dx_confirm", stock=html.escape(l10n("dx_sample_stock")))
        rows = [[InlineKeyboardButton(text=l10n("dx_btn_yes"), callback_data=f"dl:xok:{TEST_DEAL}:0"),
                 _back_button(l10n, TEST_DEAL)]]
        await _answer(query)
        await _show_extra_step(query, fixer, deal_id, block, rows)
        return
    deal, extras = await _load_deal_extras(query, fixer, deal_id)
    if deal is None:
        return
    stock = None
    if parts[1] == "xs" and len(parts) > 3 and parts[3].lstrip("-").isdigit():
        stock = stock_at(fixer, int(parts[3]))
        if stock not in extras:
            stock = None
    elif len(extras) == 1:
        stock = extras[0]
    if stock is None:
        block = extra_choose_block(fixer)
        rows = extra_choose_buttons(fixer, extras, f"dl:xs:{deal_id}") + [[_back_button(l10n, deal_id)]]
    else:
        block = extra_confirm_block(fixer, stock)
        rows = [[InlineKeyboardButton(text=l10n("dx_btn_yes"),
                                      callback_data=f"dl:xok:{deal_id}:{stock_number(fixer, stock)}"),
                 _back_button(l10n, deal_id)]]
    await _answer(query)
    await _show_extra_step(query, fixer, deal_id, block, rows)


@router.callback_query(F.data.startswith("dl:xb:"))
async def cb_extra_back(query: CallbackQuery, fixer) -> None:
    await _answer(query)
    await restore_new_deal(query, fixer, query.data.split(":")[2])


@router.callback_query(F.data.startswith("dl:xok:"))
async def cb_extra_ok(query: CallbackQuery, fixer) -> None:
    """«✅ Выдать»: позиция с доп. склада — в чат сделки, затем снова уведомление."""
    from .deals_in_work import deliver_extra, extra_result_text, stock_at

    l10n = fixer.l10n
    parts = query.data.split(":")
    deal_id = parts[2]
    if deal_id == TEST_DEAL:
        await _answer(query, l10n("dx_test"), alert=True)
        await restore_new_deal(query, fixer, deal_id)
        return
    deal, extras = await _load_deal_extras(query, fixer, deal_id)
    if deal is None:
        return
    stock = stock_at(fixer, int(parts[3])) if len(parts) > 3 and parts[3].isdigit() else None
    chat_id = getattr(getattr(deal, "chat", None), "id", None)
    if not chat_id:
        chat_id = parse_deal_notification(query.message.caption or query.message.text or "").get("chat_id")
    if not chat_id or chat_id == "—":
        await _answer(query, l10n("dw_give_no_chat"), alert=True)
        return
    if stock not in extras:
        result, error = "none", None
    else:
        result, error = await asyncio.to_thread(deliver_extra, fixer, deal, chat_id, stock)
    await _answer(query, extra_result_text(l10n, result, error, stock or "?"), alert=True)
    await restore_new_deal(query, fixer, deal_id)


@router.callback_query(F.data == "dl:test")
async def cb_confirm_test(query: CallbackQuery, fixer) -> None:
    """Кнопка из образца в «Настройки → Тесты»: ничего не отправляет на Playerok."""
    await _answer(query, fixer.l10n("deal_confirm_test"), alert=True)
    await collapse(query, fixer)


def _is_not_found(exc: Exception) -> bool:
    """404 «Не удалось найти в базе данных запись с указанным айди» от Playerok."""
    if not isinstance(exc, RequestPlayerokError):
        return False
    status = getattr(getattr(exc, "response", None), "status_code", None)
    return status == 404 or (exc.error_code or "").upper() == "NOT_FOUND"


async def _confirm_with_retry(fixer, deal_id: str) -> None:
    """updateDeal → SENT; на 404 (сделка только что появилась) — ещё пара попыток с паузой."""
    for delay in (*NOT_FOUND_RETRY_DELAYS, None):
        try:
            await asyncio.to_thread(fixer.account.update_deal, deal_id, ItemDealStatuses.SENT)
            return
        except Exception as exc:
            if delay is None or not _is_not_found(exc):
                raise
            logger.info("[deal] Сделка {} ещё не найдена Playerok — повтор через {} с", deal_id, delay)
            await asyncio.sleep(delay)


@router.callback_query(F.data.startswith("dl:ok:"))
async def cb_confirm(query: CallbackQuery, fixer) -> None:
    l10n = fixer.l10n
    deal_id = query.data.split(":", 2)[2]
    if fixer.account is None:
        await _answer(query, l10n("deal_confirm_offline"), alert=True)
        return
    try:
        await _confirm_with_retry(fixer, deal_id)
    except Exception as exc:
        if _is_not_found(exc):
            logger.warning("[deal] Playerok пока не находит сделку {} для подтверждения", deal_id)
            await _answer(query, l10n("deal_confirm_not_ready"), alert=True)
            return
        logger.exception("[deal] Не удалось подтвердить выдачу по сделке {}", deal_id)
        reason = str(exc).strip() or type(exc).__name__
        await _answer(query, l10n("deal_confirm_failed", error=reason[:150]), alert=True)
        return
    logger.info("[deal] Выдача по сделке {} подтверждена из Telegram", deal_id)
    tracker = getattr(fixer, "deals_in_work", None)
    if tracker is not None:
        tracker.mark_sent(deal_id)
    await _answer(query, l10n("deal_confirm_ok"), alert=True)
    await collapse(query, fixer)
