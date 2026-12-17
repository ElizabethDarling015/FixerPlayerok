"""Кнопка «🔑 Обновить токен»: следующий текст админа — это токен.

Бот сразу старается удалить присланное сообщение (в личном чате Telegram этого не даёт —
тогда сообщение остаётся в переписке). Ввод принимается любой: не-токен и токен, который
не принял сервер, не применяются — бот присылает ошибку и продолжает ждать, отменить можно
кнопкой. Годный токен сохраняется в main.toml, бот переподключается с ним к Playerok.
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


def token_input_active(message: Message, fixer) -> bool:
    """Фильтр: в этом чате ждут токен (кнопка «Обновить токен» нажата)."""
    return message.chat.id in getattr(fixer, "token_input_mode", set())


@router.callback_query(F.data == "tok:update")
async def cb_token_update(query: CallbackQuery, fixer) -> None:
    """Ждём токен следующим сообщением из этого чата."""
    fixer.token_input_mode.add(query.message.chat.id)
    await query.message.answer(fixer.l10n("token_input_prompt"), reply_markup=cancel_keyboard(fixer.l10n))
    with contextlib.suppress(Exception):
        await query.answer()


@router.callback_query(F.data == "tok:cancel")
async def cb_token_cancel(query: CallbackQuery, fixer) -> None:
    fixer.token_input_mode.discard(query.message.chat.id)
    await query.message.edit_text(fixer.l10n("token_input_cancelled"), reply_markup=None)
    with contextlib.suppress(Exception):
        await query.answer()


@router.message(F.text, ~F.text.startswith("/"), token_input_active)
async def on_token_message(message: Message, fixer) -> None:
    l10n = fixer.l10n
    with contextlib.suppress(Exception):
        await message.delete()  # в личном чате Telegram удаления не даёт — остаётся в переписке
    cookies = normalize_cookies(message.text or "")
    if cookies is None:
        await message.answer(l10n("token_bad_format", reason=l10n("token_not_a_token")))
        return  # режим ввода остаётся активным
    problem = check_token(cookies)
    if problem:
        await message.answer(l10n("token_bad_format", reason=problem))
        return
    await message.answer(l10n("token_checking"))
    probe = Account(
        cookies=cookies,
        user_agent=fixer.settings.playerok.user_agent,
        proxy=fixer._resolve_playerok_proxy_url(),
        requests_timeout=int(fixer.settings.playerok.requests_timeout),
    )
    try:
        await asyncio.to_thread(probe.get)
    except UnauthorizedError as exc:
        await message.answer(l10n("token_rejected", reason=str(exc)))
        return
    except RequestSendingError:
        await message.answer(l10n("token_network_error"))
        return
    username = getattr(probe, "username", None) or "?"
    fixer.settings.playerok.cookies = cookies
    try:
        save_main_settings(fixer.settings)
    except Exception:
        logger.exception("Не удалось сохранить main.toml — токен применён только до перезапуска")
    fixer.token_input_mode.discard(message.chat.id)
    await message.answer(l10n("notif_token_applied", username=username))
    await fixer.restart_playerok_connection()
