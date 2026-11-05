"""«➕ Пополнить» в разделе «💳 Баланс»: способ → сумма → ссылки на оплату → зачисление.

* Способы и лимиты — с Playerok при каждом открытии (шлюзы и комиссии меняются).
* Сумма — сообщением: оно удаляется, следующий шаг или ошибка «⚠️ …» — в том же сообщении.
* Платёж: «🏦 Оплатить в приложении банка» (ссылка СБП — на телефоне сразу открывает банк;
  есть, если шлюз её отдал) и «🔗 Страница оплаты» (QR и все способы шлюза). Платите вы сами —
  бот ничего не списывает.
* Зачисление бот проверяет сам (раз в `TRACK_EVERY` секунд, до `TRACK_FOR`) и присылает
  отдельное «✅ Баланс пополнен»; «🔄 Проверить оплату» — проверить сейчас.
"""
from __future__ import annotations

import asyncio
import html
import time
from contextlib import suppress

from aiogram import F, Router
from aiogram.dispatcher.event.bases import SkipHandler
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from loguru import logger

from ...topup import Payment, deposit_status, gateway_details
from .common import nav_row, remember_panel, safe_edit, show_in_panel, with_error

router = Router(name="topup")

TRACK_EVERY = 10
TRACK_FOR = 30 * 60
WAIT_SECONDS = 10 * 60
#: Последний платёж каждого админа (tg user id → платёж) — для «🔄 Проверить оплату».
_payments: dict[int, Payment] = {}
_trackers: dict[int, asyncio.Task] = {}
#: Методы внутри способа — человеческие названия.
METHOD_NAMES = {"MIR": "МИР", "VISA_MASTERCARD": "Visa / Mastercard", "ERIP": "ЕРИП"}
DONE_STATUSES = {"CONFIRMED"}
FAIL_STATUSES = {"FAILED", "ROLLED_BACK"}


class TopupStates(StatesGroup):
    amount = State()


def money(value) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return f"{value} ₽"
    text = f"{number:,.2f}".rstrip("0").rstrip(".").replace(",", " ")
    return text + " ₽"


def _btn(text: str, data: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=data)


async def _answer(query: CallbackQuery, text: str | None = None, alert: bool = False) -> None:
    with suppress(Exception):
        await query.answer(text, show_alert=alert)


def _limits(provider) -> str:
    low, high = getattr(provider, "min_in", None), getattr(provider, "max_in", None)
    if low is None and high is None:
        return "—"
    return f"{money(low or 0)} – {money(high) if high else '…'}"


# ----------------------------------------------------------------------
# Экраны
# ----------------------------------------------------------------------

def build_methods_screen(l10n, providers) -> tuple[str, InlineKeyboardMarkup]:
    lines = [l10n("tp_title"), "━━━━━━━━━━━━━━━━━━━", l10n("tp_methods_header")]
    for p in providers:
        lines.append(f"• <b>{html.escape(p.name or p.id)}</b> — {_limits(p)}")
    lines.append(l10n("tp_fee_note"))
    rows = [[_btn(p.name or p.id, f"tp:m:{p.id}")] for p in providers]
    rows.append([_btn(l10n("btn_back"), "wd"), *nav_row(l10n)])
    return "\n".join(lines), InlineKeyboardMarkup(inline_keyboard=rows)


def build_submethods_screen(l10n, provider) -> tuple[str, InlineKeyboardMarkup]:
    rows = [[_btn(METHOD_NAMES.get(m, m), f"tp:pm:{provider.id}:{m}")] for m in provider.payment_methods]
    rows.append([_btn(l10n("btn_back"), "tp"), *nav_row(l10n)])
    return l10n("tp_choose_submethod", method=html.escape(provider.name or provider.id)), \
        InlineKeyboardMarkup(inline_keyboard=rows)


def amount_prompt(l10n, data: dict) -> tuple[str, InlineKeyboardMarkup]:
    method = data.get("name") or data.get("provider")
    if data.get("submethod"):
        method += " · " + METHOD_NAMES.get(data["submethod"], data["submethod"])
    text = l10n("tp_amount_prompt", method=html.escape(method),
                min=money(data["min"]) if data.get("min") is not None else "—",
                max=money(data["max"]) if data.get("max") else "—")
    return text, InlineKeyboardMarkup(inline_keyboard=[[_btn(l10n("btn_cancel"), "tp")]])


def amount_error(l10n, data: dict, raw: str) -> tuple[int | None, str | None]:
    digits = raw.replace(" ", "").replace("₽", "").replace("р", "")
    if not digits.isdigit() or int(digits) <= 0:
        return None, l10n("tp_err_amount")
    amount = int(digits)
    if data.get("min") is not None and amount < data["min"]:
        return None, l10n("tp_err_min", min=money(data["min"]))
    if data.get("max") and amount > data["max"]:
        return None, l10n("tp_err_max", max=money(data["max"]))
    return amount, None


def build_payment_screen(l10n, payment: Payment, notice: str | None = None) -> tuple[str, InlineKeyboardMarkup]:
    pay = l10n("tp_to_pay", amount=money(payment.to_pay)) if payment.to_pay else l10n("tp_to_pay_unknown")
    text = l10n("tp_payment", amount=money(payment.amount), method=html.escape(payment.provider_name), pay=pay)
    if notice:
        text = notice + "\n\n" + text
    rows = []
    if payment.bank_url:
        rows.append([InlineKeyboardButton(text=l10n("tp_btn_bank"), url=payment.bank_url)])
    rows.append([InlineKeyboardButton(text=l10n("tp_btn_page"), url=payment.url)])
    rows.append([_btn(l10n("tp_btn_check"), "tp:chk")])
    rows.append([_btn(l10n("btn_back"), "wd"), *nav_row(l10n)])
    return text, InlineKeyboardMarkup(inline_keyboard=rows)


# ----------------------------------------------------------------------
# Хендлеры
# ----------------------------------------------------------------------

async def _online(query: CallbackQuery, fixer) -> bool:
    if fixer.account is not None and getattr(fixer, "playerok_connected", True):
        return True
    await _answer(query, fixer.l10n("wd_offline"), alert=True)
    return False


async def _providers(fixer) -> list:
    return await asyncio.to_thread(fixer.account.get_deposit_providers)


@router.callback_query(F.data == "tp")
async def cb_methods(query: CallbackQuery, fixer, state: FSMContext) -> None:
    await state.clear()
    if not await _online(query, fixer):
        return
    await _answer(query)
    l10n = fixer.l10n
    try:
        providers = await _providers(fixer)
    except Exception as exc:
        logger.warning("[пополнение] Способы пополнения не загрузились: {}", exc)
        await safe_edit(query.message, l10n("tp_title") + "\n\n" + l10n("wd_failed", error=html.escape(str(exc)[:200])),
                        InlineKeyboardMarkup(inline_keyboard=[[_btn(l10n("btn_back"), "wd"), *nav_row(l10n)]]))
        return
    await safe_edit(query.message, *build_methods_screen(l10n, providers))


async def _ask_amount(query: CallbackQuery, fixer, state: FSMContext, provider, submethod: str | None) -> None:
    data = {"provider": provider.id, "name": provider.name or provider.id, "submethod": submethod,
            "min": provider.min_in, "max": provider.max_in, "since": time.time()}
    await state.set_state(TopupStates.amount)
    await state.update_data(**data)
    await remember_panel(state, query.message)
    await safe_edit(query.message, *amount_prompt(fixer.l10n, data))


async def _find_provider(query: CallbackQuery, fixer, provider_id: str):
    try:
        providers = await _providers(fixer)
    except Exception as exc:
        await _answer(query, fixer.l10n("wd_failed", error=str(exc)[:150]), alert=True)
        return None
    provider = next((p for p in providers if p.id == provider_id), None)
    if provider is None:
        await _answer(query, fixer.l10n("tp_err_gone"), alert=True)
    return provider


@router.callback_query(F.data.startswith("tp:m:"))
async def cb_method(query: CallbackQuery, fixer, state: FSMContext) -> None:
    if not await _online(query, fixer):
        return
    provider = await _find_provider(query, fixer, query.data.split(":", 2)[2])
    if provider is None:
        return
    await _answer(query)
    if provider.payment_methods:
        await safe_edit(query.message, *build_submethods_screen(fixer.l10n, provider))
        return
    await _ask_amount(query, fixer, state, provider, None)


@router.callback_query(F.data.startswith("tp:pm:"))
async def cb_submethod(query: CallbackQuery, fixer, state: FSMContext) -> None:
    if not await _online(query, fixer):
        return
    _, _, provider_id, submethod = query.data.split(":", 3)
    provider = await _find_provider(query, fixer, provider_id)
    if provider is None:
        return
    await _answer(query)
    await _ask_amount(query, fixer, state, provider, submethod)


@router.message(StateFilter(TopupStates.amount), F.text)
async def on_amount(message: Message, state: FSMContext, fixer) -> None:
    l10n = fixer.l10n
    data = await state.get_data()
    if message.reply_to_message is not None or time.time() - data.get("since", 0) > WAIT_SECONDS:
        await state.clear()
        raise SkipHandler()
    amount, error = amount_error(l10n, data, (message.text or "").strip())
    if error:
        text, markup = amount_prompt(l10n, data)
        await show_in_panel(message, state, with_error(error, text), markup)
        return
    try:
        url = await asyncio.to_thread(fixer.account.create_payment_url, amount, data["provider"],
                                      data.get("submethod"))
    except Exception as exc:
        logger.warning("[пополнение] Платёж не создан: {}", exc)
        text, markup = amount_prompt(l10n, data)
        await show_in_panel(message, state, with_error(l10n("tp_err_create", error=html.escape(str(exc)[:200])),
                                                       text), markup)
        return
    if not url:
        text, markup = amount_prompt(l10n, data)
        await show_in_panel(message, state, with_error(l10n("tp_err_create", error="—"), text), markup)
        return
    payment = Payment(amount=amount, provider_id=data["provider"], provider_name=data.get("name") or data["provider"],
                      url=url)
    payment = await asyncio.to_thread(gateway_details, payment)
    logger.info("[пополнение] Платёж {} ₽ ({}) создан, к оплате: {}", amount, payment.provider_id, payment.to_pay)
    user_id = message.from_user.id if message.from_user else 0
    _payments[user_id] = payment
    await show_in_panel(message, state, *build_payment_screen(l10n, payment))
    await state.clear()
    _start_tracker(fixer, message.bot, message.chat.id, user_id, payment)


@router.callback_query(F.data == "tp:chk")
async def cb_check(query: CallbackQuery, fixer) -> None:
    l10n = fixer.l10n
    payment = _payments.get(query.from_user.id)
    if payment is None:
        await _answer(query, l10n("tp_err_no_payment"), alert=True)
        return
    if not await _online(query, fixer):
        return
    try:
        status = await asyncio.to_thread(deposit_status, fixer.account, payment)
    except Exception as exc:
        await _answer(query, l10n("wd_failed", error=str(exc)[:150]), alert=True)
        return
    if status in DONE_STATUSES:
        await _answer(query)
        _payments.pop(query.from_user.id, None)
        _stop_tracker(query.from_user.id)
        await safe_edit(query.message, await _done_text(fixer, payment),
                        InlineKeyboardMarkup(inline_keyboard=[[_btn(l10n("btn_back"), "wd"), *nav_row(l10n)]]))
        return
    if status in FAIL_STATUSES:
        await _answer(query, l10n("tp_failed_alert"), alert=True)
        return
    await _answer(query, l10n("tp_not_yet"), alert=True)


# ----------------------------------------------------------------------
# Слежение за зачислением
# ----------------------------------------------------------------------

async def _done_text(fixer, payment: Payment) -> str:
    balance = "?"
    with suppress(Exception):
        await asyncio.to_thread(fixer.account.get_balance)
        value = getattr(getattr(getattr(fixer.account, "profile", None), "balance", None), "value", None)
        if value is not None:
            balance = money(value)
    return fixer.l10n("tp_done", amount=money(payment.amount), method=html.escape(payment.provider_name),
                      balance=balance)


def _stop_tracker(user_id: int) -> None:
    task = _trackers.pop(user_id, None)
    if task is not None and not task.done():
        task.cancel()


def _start_tracker(fixer, bot, chat_id: int, user_id: int, payment: Payment) -> None:
    _stop_tracker(user_id)
    task = asyncio.get_running_loop().create_task(_track(fixer, bot, chat_id, user_id, payment))
    _trackers[user_id] = task


async def _track(fixer, bot, chat_id: int, user_id: int, payment: Payment) -> None:
    """Ждёт зачисления и присылает отдельное уведомление (экран оплаты к этому времени
    мог смениться — его не трогаем)."""
    l10n = fixer.l10n
    close = InlineKeyboardMarkup(inline_keyboard=[[_btn(l10n("btn_close"), "close")]])
    deadline = time.monotonic() + TRACK_FOR
    try:
        while time.monotonic() < deadline:
            await asyncio.sleep(TRACK_EVERY)
            if _payments.get(user_id) is not payment or fixer.account is None:
                return
            try:
                status = await asyncio.to_thread(deposit_status, fixer.account, payment)
            except Exception as exc:
                logger.debug("[пополнение] Статус зачисления не получен: {}", exc)
                continue
            if status in DONE_STATUSES:
                _payments.pop(user_id, None)
                logger.info("[пополнение] Зачислено {} ₽ ({})", payment.amount, payment.provider_id)
                await bot.send_message(chat_id, await _done_text(fixer, payment), reply_markup=close)
                return
            if status in FAIL_STATUSES:
                _payments.pop(user_id, None)
                await bot.send_message(chat_id, l10n("tp_failed", amount=money(payment.amount)), reply_markup=close)
                return
    except asyncio.CancelledError:
        raise
    except Exception:
        logger.exception("[пополнение] Слежение за зачислением упало")
    finally:
        if _trackers.get(user_id) is asyncio.current_task():
            _trackers.pop(user_id, None)
