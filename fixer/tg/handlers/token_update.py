"""Кнопка «🔑 Обновить токен»: следующий текст админа — это cookies.

Все стадии живут в одном сообщении: «Обновить токен» (в алерте «Токен просрочен» или
в меню настроек) редактирует это же сообщение в подсказку ввода, дальше сообщение меняется
на месте: «проверяю…» → «принят» (или ошибка — и ввод продолжается). Бот сразу старается
удалить присланное сообщение (в личном чате Telegram этого не даёт — тогда сообщение
остаётся в переписке). Отмена выводит в том же сообщении кнопку «Закрыть».

Cookies такие большие, что Telegram режет их на несколько сообщений (лимит ~4096 символов),
поэтому бот копит присланные части и применяет всё вместе: как только в них появится
`refresh` (или после кнопки «Готово»). Куки дописываются к хранимым: `token`/`access`/`refresh`
обновляются, служебные (`__ddg5_` и прочие) остаются из прошлой сессии — их заново копировать
не нужно.
"""
from __future__ import annotations

import asyncio
import contextlib
import re

from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from loguru import logger

from playerokapi.account import Account
from playerokapi.common.exceptions import RequestSendingError, UnauthorizedError
from playerokapi.common.utils import parse_cookies_string

from ...first_setup import check_token, normalize_cookies
from ...settings import save_main_settings

router = Router(name="token_update")

#: Новая пара `имя=` в начале присланного куска (отделяем `; `), а не продолжение оборванной.
_PAIR_RE = re.compile(r"^[A-Za-z_][\w.\-]*=")


def cancel_keyboard(l10n) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=l10n("token_btn_cancel"), callback_data="tok:cancel")
    ]])


def parts_keyboard(l10n) -> InlineKeyboardMarkup:
    """«Готово» — применить собранные части сейчас; «Отменить ввод» — сбросить."""
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=l10n("token_btn_done"), callback_data="tok:done"),
        InlineKeyboardButton(text=l10n("token_btn_cancel"), callback_data="tok:cancel"),
    ]])


def close_keyboard(l10n) -> InlineKeyboardMarkup:
    """«Закрыть» — удаляет сообщение (обработчик «close» в menu.py)."""
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=l10n("btn_close"), callback_data="close")
    ]])


def token_input_active(message: Message, fixer) -> bool:
    """Фильтр: в этом чате ждут токен (кнопка «Обновить токен» нажата)."""
    return message.chat.id in getattr(fixer, "token_input_mode", set())


def _cookie_part(text: str) -> bool:
    """Похоже ли сообщение на часть cookies (`имя=…` или JWT) — иначе это посторонний текст."""
    text = text.strip()
    return "=" in text or text.startswith("eyJ")


def _join_parts(parts: list[str]) -> str:
    """Склеивает присланные части в одну строку cookies.

    Новый кусок с `имя=` отделяем `; `, продолжение оборванного значения (часть без `имя=`
    или доклейка после `имя=`) — вплотную. Пустые куски пропускаем.
    """
    out = ""
    for part in parts:
        part = part.strip()
        if not part:
            continue
        if out:
            if out.endswith("=") or not _PAIR_RE.match(part):
                pass  # продолжение оборванного значения — доклеиваем вплотную
            elif out.endswith(";"):
                out += " "  # разделитель уже в хвосте — доклеиваем после него
            else:
                out += "; "  # новая пара имя=значение
        out += part
    return out


def _has_refresh(cookies: str) -> bool:
    return any(part.strip().startswith("refresh=") for part in cookies.split(";"))


def _merge_cookies(stored: str, cookies: str) -> str:
    """Новые куки дописываются к хранимым: token/access/refresh обновляются,
    служебные (__ddg5_ и прочие) остаются из прошлой сессии бота."""
    merged: dict[str, str] = parse_cookies_string(stored or "")
    merged.update(parse_cookies_string(cookies))
    return "; ".join(f"{k}={v}" for k, v in merged.items())


async def _flow_edit(fixer, chat, text: str, markup=None) -> None:
    """Меняет сообщение флоу ввода токена на месте; если оно недоступно (старше 48 часов) —
    шлёт текст новым сообщением и дальше редактирует уже его."""
    flow = fixer.token_input_msg.get(chat.id)
    if flow is not None:
        with contextlib.suppress(Exception):
            await flow.edit_text(text, reply_markup=markup)
            return
    fixer.token_input_msg[chat.id] = await fixer.bot.send_message(chat.id, text, reply_markup=markup)


async def _apply_cookies(fixer, chat, l10n, cookies: str) -> None:
    """Серверная проверка и применение: дописываем к хранимым, сохраняем, перезапускаем связь."""
    merged = _merge_cookies(fixer.settings.playerok.cookies, cookies)
    await _flow_edit(fixer, chat, l10n("token_checking"))
    probe = Account(
        cookies=merged,
        user_agent=fixer.settings.playerok.user_agent,
        proxy=fixer._resolve_playerok_proxy_url(),
        requests_timeout=int(fixer.settings.playerok.requests_timeout),
    )
    try:
        await asyncio.to_thread(probe.get)
    except UnauthorizedError as exc:
        fixer.token_input_parts.pop(chat.id, None)
        await _flow_edit(fixer, chat, l10n("token_rejected", reason=str(exc)), cancel_keyboard(l10n))
        return  # сервер отверг — начинаем сбор заново, ввод продолжается
    except RequestSendingError:
        await _flow_edit(fixer, chat, l10n("token_network_error"), cancel_keyboard(l10n))
        return
    except Exception:
        logger.exception("Не удалось проверить токен на сервере Playerok")
        await _flow_edit(fixer, chat, l10n("token_network_error"), cancel_keyboard(l10n))
        return
    username = getattr(probe, "username", None) or "?"
    fixer.settings.playerok.cookies = merged
    try:
        save_main_settings(fixer.settings)
    except Exception:
        logger.exception("Не удалось сохранить main.toml — токен применён только до перезапуска")
    fixer.token_input_mode.discard(chat.id)
    fixer.token_input_parts.pop(chat.id, None)
    await _flow_edit(fixer, chat, l10n("notif_token_applied", username=username), close_keyboard(l10n))
    fixer.token_input_msg.pop(chat.id, None)
    await fixer.restart_playerok_connection()


@router.callback_query(F.data == "tok:update")
async def cb_token_update(query: CallbackQuery, fixer) -> None:
    """Это же сообщение превращаем в подсказку ввода и ждём cookies из этого чата."""
    chat_id = query.message.chat.id
    fixer.token_input_mode.add(chat_id)
    fixer.token_input_parts.pop(chat_id, None)  # новая сессия ввода — без старых частей
    markup = cancel_keyboard(fixer.l10n)
    prompt = fixer.l10n("token_input_prompt")
    with contextlib.suppress(Exception):
        await query.message.edit_text(prompt, reply_markup=markup)
        fixer.token_input_msg[chat_id] = query.message
    if chat_id not in fixer.token_input_msg:  # сообщение старше 48 ч — Telegram не даёт редактировать
        fixer.token_input_msg[chat_id] = await fixer.bot.send_message(chat_id, prompt, reply_markup=markup)
    with contextlib.suppress(Exception):
        await query.answer()


@router.callback_query(F.data == "tok:done")
async def cb_token_done(query: CallbackQuery, fixer) -> None:
    """«Готово»: проверяем собранные части и применяем (даже если refresh ещё не пришёл)."""
    l10n = fixer.l10n
    chat = query.message.chat
    cookies = normalize_cookies(_join_parts(fixer.token_input_parts.get(chat.id) or []))
    if cookies is None:
        await _flow_edit(fixer, chat, l10n("token_bad_format", reason=l10n("token_not_a_token")),
                         parts_keyboard(l10n))
    else:
        problem = check_token(cookies)
        if problem:
            await _flow_edit(fixer, chat, l10n("token_bad_format", reason=problem), parts_keyboard(l10n))
        else:
            await _apply_cookies(fixer, chat, l10n, cookies)
    with contextlib.suppress(Exception):
        await query.answer()


@router.callback_query(F.data == "tok:cancel")
async def cb_token_cancel(query: CallbackQuery, fixer) -> None:
    chat_id = query.message.chat.id
    fixer.token_input_mode.discard(chat_id)
    fixer.token_input_msg.pop(chat_id, None)
    fixer.token_input_parts.pop(chat_id, None)
    await query.message.edit_text(fixer.l10n("token_input_cancelled"), reply_markup=close_keyboard(fixer.l10n))
    with contextlib.suppress(Exception):
        await query.answer()


@router.message(F.text, ~F.text.startswith("/"), token_input_active)
async def on_token_message(message: Message, fixer) -> None:
    l10n = fixer.l10n
    chat = message.chat
    with contextlib.suppress(Exception):
        await message.delete()  # в личном чате Telegram удаления не даёт — остаётся в переписке
    text = (message.text or "").strip()
    parts = fixer.token_input_parts.setdefault(chat.id, [])

    if not _cookie_part(text):
        if not parts:
            await _flow_edit(fixer, chat, l10n("token_bad_format", reason=l10n("token_not_a_token")),
                             cancel_keyboard(l10n))
        else:
            await _flow_edit(fixer, chat, l10n("token_part_junk"), parts_keyboard(l10n))
        return  # режим ввода остаётся активным

    parts.append(text)
    buffer = _join_parts(parts)
    cookies = normalize_cookies(buffer)
    if cookies is None:
        # token= ещё нет (например, начали с access) — просто ждём остальные части.
        await _flow_edit(fixer, chat, l10n("token_part_ack", n=len(parts), chars=len(buffer)),
                         parts_keyboard(l10n))
        return
    problem = check_token(cookies)
    if problem is None:
        if _has_refresh(cookies) or (len(parts) == 1 and "=" not in text):
            # Собрали всё (refresh пришёл) — или прислали голый JWT целиком: применяем сами.
            await _apply_cookies(fixer, chat, l10n, cookies)
        else:
            await _flow_edit(fixer, chat, l10n("token_part_ack", n=len(parts), chars=len(buffer)),
                             parts_keyboard(l10n))
        return
    if "просрочен" in problem:  # check_token вернул «token просрочен» — начинать сбор бессмысленно
        fixer.token_input_parts[chat.id] = []
        await _flow_edit(fixer, chat, l10n("token_bad_format", reason=problem), cancel_keyboard(l10n))
        return
    # Значение оборвалось посередине — ждём продолжение (или «Готово», если это всё).
    await _flow_edit(fixer, chat, l10n("token_part_soft", n=len(parts), chars=len(buffer)),
                     parts_keyboard(l10n))
