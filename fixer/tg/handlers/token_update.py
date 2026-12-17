"""Кнопка «🔑 Обновить токен»: следующий текст админа — это токен.

Все стадии живут в одном сообщении: «Обновить токен» (в алерте «Токен просрочен» или
в меню настроек) редактирует это же сообщение в подсказку ввода, дальше сообщение меняется
на месте: «проверяю…» → «принят» (или ошибка — и ввод продолжается). Бот сразу старается
удалить присланное сообщение (в личном чате Telegram этого не даёт — тогда сообщение
остаётся в переписке). Отмена выводит в том же сообщении кнопку «Закрыть».
"""
from __future__ import annotations

import asyncio
import contextlib

from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from loguru import logger

from playerokapi.account import Account
from playerokapi.common.exceptions import RequestSendingError, UnauthorizedError

from ...first_setup import check_token, normalize_cookies
from ...settings import save_main_settings

router = Router(name="token_update")


def cancel_keyboard(l10n) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=l10n("token_btn_cancel"), callback_data="tok:cancel")
    ]])


def close_keyboard(l10n) -> InlineKeyboardMarkup:
    """«Закрыть» — удаляет сообщение (обработчик «close» в menu.py)."""
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=l10n("btn_close"), callback_data="close")
    ]])


def token_input_active(message: Message, fixer) -> bool:
    """Фильтр: в этом чате ждут токен (кнопка «Обновить токен» нажата)."""
    return message.chat.id in getattr(fixer, "token_input_mode", set())


async def _flow_edit(fixer, chat, text: str, markup=None) -> None:
    """Меняет сообщение флоу ввода токена на месте; если оно недоступно (старше 48 часов) —
    шлёт текст новым сообщением и дальше редактирует уже его."""
    flow = fixer.token_input_msg.get(chat.id)
    if flow is not None:
        with contextlib.suppress(Exception):
            await flow.edit_text(text, reply_markup=markup)
            return
    fixer.token_input_msg[chat.id] = await fixer.bot.send_message(chat.id, text, reply_markup=markup)


@router.callback_query(F.data == "tok:update")
async def cb_token_update(query: CallbackQuery, fixer) -> None:
    """Это же сообщение превращаем в подсказку ввода и ждём токен из этого чата."""
    chat_id = query.message.chat.id
    fixer.token_input_mode.add(chat_id)
    markup = cancel_keyboard(fixer.l10n)
    prompt = fixer.l10n("token_input_prompt")
    with contextlib.suppress(Exception):
        await query.message.edit_text(prompt, reply_markup=markup)
        fixer.token_input_msg[chat_id] = query.message
    if chat_id not in fixer.token_input_msg:  # сообщение старше 48 ч — Telegram не даёт редактировать
        fixer.token_input_msg[chat_id] = await fixer.bot.send_message(chat_id, prompt, reply_markup=markup)
    with contextlib.suppress(Exception):
        await query.answer()


@router.callback_query(F.data == "tok:cancel")
async def cb_token_cancel(query: CallbackQuery, fixer) -> None:
    chat_id = query.message.chat.id
    fixer.token_input_mode.discard(chat_id)
    fixer.token_input_msg.pop(chat_id, None)
    await query.message.edit_text(fixer.l10n("token_input_cancelled"), reply_markup=close_keyboard(fixer.l10n))
    with contextlib.suppress(Exception):
        await query.answer()


@router.message(F.text, ~F.text.startswith("/"), token_input_active)
async def on_token_message(message: Message, fixer) -> None:
    l10n = fixer.l10n
    chat = message.chat
    with contextlib.suppress(Exception):
        await message.delete()  # в личном чате Telegram удаления не даёт — остаётся в переписке
    cookies = normalize_cookies(message.text or "")
    if cookies is None:
        await _flow_edit(fixer, chat, l10n("token_bad_format", reason=l10n("token_not_a_token")),
                         cancel_keyboard(l10n))
        return  # режим ввода остаётся активным
    problem = check_token(cookies)
    if problem:
        await _flow_edit(fixer, chat, l10n("token_bad_format", reason=problem), cancel_keyboard(l10n))
        return
    await _flow_edit(fixer, chat, l10n("token_checking"))
    probe = Account(
        cookies=cookies,
        user_agent=fixer.settings.playerok.user_agent,
        proxy=fixer._resolve_playerok_proxy_url(),
        requests_timeout=int(fixer.settings.playerok.requests_timeout),
    )
    try:
        await asyncio.to_thread(probe.get)
    except UnauthorizedError as exc:
        await _flow_edit(fixer, chat, l10n("token_rejected", reason=str(exc)), cancel_keyboard(l10n))
        return
    except RequestSendingError:
        await _flow_edit(fixer, chat, l10n("token_network_error"), cancel_keyboard(l10n))
        return
    username = getattr(probe, "username", None) or "?"
    fixer.settings.playerok.cookies = cookies
    try:
        save_main_settings(fixer.settings)
    except Exception:
        logger.exception("Не удалось сохранить main.toml — токен применён только до перезапуска")
    fixer.token_input_mode.discard(chat.id)
    await _flow_edit(fixer, chat, l10n("notif_token_applied", username=username), close_keyboard(l10n))
    fixer.token_input_msg.pop(chat.id, None)
    await fixer.restart_playerok_connection()
