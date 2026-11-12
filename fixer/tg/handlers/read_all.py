"""«📖 Прочитать все» (Глобальные переключатели): все чаты с непрочитанным — прочитанными.

Нажатие → бот ищет чаты с непрочитанным (поддержка и уведомления площадки — тоже) и
показывает их списком с подтверждением «✅ Прочитать / ❌ Отмена». После «✅» отмечает
прочитанными ровно те чаты, что были в списке, — по одному запросу `markChatAsRead` на чат
(отдельного «прочитать всё» в API Playerok нет), с паузой между ними. Ход и итог — в том же
сообщении бота.

Сколько чатов искать, бот знает заранее: это счётчик профиля `unreadChatsCounter` (его же
показывают кнопка и главное меню). Как только найдено столько — список дальше не листается.
"""
from __future__ import annotations

import asyncio
import html
import time
from contextlib import suppress

from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
from loguru import logger

from .. import chat_kinds
from .common import nav_row, safe_edit
from .menu import build_toggles_menu, unread_chats_count

router = Router(name="read_all")

#: Сколько чатов просить у Playerok за запрос и предел запросов (защита от зацикливания курсора).
FETCH_CHUNK = 24
FETCH_MAX_REQUESTS = 10
#: Пауза между отметками — чтобы не дразнить антибот Playerok.
MARK_PAUSE = 0.4
#: Как часто обновлять «⏳ … 3/12» (Telegram не любит частые правки одного сообщения).
PROGRESS_EVERY = 1.5
#: Сколько чатов показывать в списке подтверждения.
LIST_LIMIT = 15

#: Найденные чаты по сообщению бота: (tg-чат, id сообщения) → [(id чата, подпись, непрочитанных)].
_pending: dict[tuple[int, int], list[tuple[str, str, int]]] = {}
#: Идёт ли отметка прямо сейчас (второе нажатие «✅» не запускает её заново).
_running = False


def _unread(chat) -> int:
    count = getattr(chat, "unread_messages_counter", None)
    return count if isinstance(count, int) and count > 0 else 0


def _pinned_ids(account) -> list[str]:
    profile = getattr(account, "profile", None)
    ids = [getattr(profile, "support_chat_id", None), getattr(profile, "system_chat_id", None)]
    return [cid for cid in ids if cid]


def find_unread_chats(account, expected: int | None) -> list:
    """Чаты с непрочитанным — из списка чатов (поддержка и уведомления площадки приходят в нём же).

    Отдельный запрос `chat` здесь не делается: у чата уведомлений Playerok отвечает на него
    404 (см. `chats._get_chat_for_view`). `expected` — сколько чатов должно быть (счётчик
    профиля): найдено столько — дальше не листаем. Поддержка и уведомления — первыми в списке.
    """
    found: dict[str, object] = {}
    cursor = None
    for _ in range(FETCH_MAX_REQUESTS):
        if expected and len(found) >= expected:
            break
        page = account.get_chats(count=FETCH_CHUNK, after_cursor=cursor)
        for chat in (getattr(page, "chats", None) or []):
            if chat is not None and chat.id and chat.id not in found and _unread(chat):
                found[chat.id] = chat
        info = getattr(page, "page_info", None)
        next_cursor = getattr(info, "end_cursor", None)
        if not (getattr(info, "has_next_page", False) and next_cursor and next_cursor != cursor):
            break
        cursor = next_cursor
    pinned = _pinned_ids(account)
    return sorted(found.values(), key=lambda c: pinned.index(c.id) if c.id in pinned else len(pinned))


def _title(chat, account) -> str:
    kind = chat_kinds.chat_kind(chat, account)
    if kind == chat_kinds.SUPPORT:
        return chat_kinds.SUPPORT_SHORT
    if kind == chat_kinds.SYSTEM:
        return chat_kinds.SYSTEM_SHORT
    return chat_kinds.chat_title(chat, account)


def build_confirm(l10n, items: list[tuple[str, str, int]]) -> tuple[str, object]:
    """Список найденных чатов и «✅ Прочитать / ❌ Отмена»."""
    lines = [f"• {html.escape(title)} 🔸{unread}" for _, title, unread in items[:LIST_LIMIT]]
    if len(items) > LIST_LIMIT:
        lines.append(l10n("ra_more", count=len(items) - LIST_LIMIT))
    text = l10n("ra_confirm", count=len(items), chats="\n".join(lines))
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text=l10n("ra_btn_go"), callback_data="ra:go"),
                InlineKeyboardButton(text=l10n("ra_btn_cancel"), callback_data="gl"))
    return text, builder.as_markup()


def _back_markup(l10n):
    builder = InlineKeyboardBuilder()
    builder.row(*nav_row(l10n, "gl"))
    return builder.as_markup()


async def _answer(query: CallbackQuery, *args, **kwargs) -> None:
    with suppress(Exception):
        await query.answer(*args, **kwargs)


def _key(message) -> tuple[int, int]:
    return message.chat.id, message.message_id


async def _search_and_confirm(query: CallbackQuery, fixer) -> None:
    """Ищет непрочитанные чаты и показывает подтверждение (или «непрочитанных нет»)."""
    l10n = fixer.l10n
    account = fixer.account
    await safe_edit(query.message, l10n("ra_searching"))
    try:
        chats = await asyncio.to_thread(find_unread_chats, account, unread_chats_count(fixer) or None)
    except Exception:
        logger.exception("[read_all] Не удалось получить список чатов")
        await safe_edit(query.message, l10n("ra_search_failed"), _back_markup(l10n))
        return
    if not chats:
        _set_profile_counter(account, 0)
        text, markup = build_toggles_menu(fixer)
        await safe_edit(query.message, text, markup)
        await _answer(query, l10n("ra_none"), show_alert=True)
        return
    items = [(chat.id, _title(chat, account), _unread(chat)) for chat in chats]
    _pending[_key(query.message)] = items
    text, markup = build_confirm(l10n, items)
    await safe_edit(query.message, text, markup)


def _set_profile_counter(account, value: int) -> None:
    """Счётчик профиля сразу после отметки (Playerok и так пришлёт свежий при следующем опросе)."""
    profile = getattr(account, "profile", None)
    if profile is not None and hasattr(profile, "unread_chats_counter"):
        with suppress(Exception):
            profile.unread_chats_counter = max(0, value)


@router.callback_query(F.data == "ra")
async def cb_read_all(query: CallbackQuery, fixer) -> None:
    l10n = fixer.l10n
    if fixer.account is None:
        await _answer(query, l10n("ra_offline"), show_alert=True)
        return
    if _running:
        await _answer(query, l10n("ra_busy"), show_alert=True)
        return
    if not unread_chats_count(fixer):
        # Счётчик профиля обновляется при каждом опросе Playerok — ему можно верить.
        await _answer(query, l10n("ra_none"), show_alert=True)
        text, markup = build_toggles_menu(fixer)
        await safe_edit(query.message, text, markup)
        return
    await _answer(query)
    await _search_and_confirm(query, fixer)


@router.callback_query(F.data == "ra:go")
async def cb_read_all_go(query: CallbackQuery, fixer) -> None:
    global _running
    l10n = fixer.l10n
    if fixer.account is None:
        await _answer(query, l10n("ra_offline"), show_alert=True)
        return
    if _running:
        await _answer(query, l10n("ra_busy"), show_alert=True)
        return
    items = _pending.pop(_key(query.message), None)
    if items is None:
        # Бот перезапускался между списком и «✅» — список мог устареть: показываем заново.
        await _answer(query)
        await _search_and_confirm(query, fixer)
        return
    await _answer(query)
    _running = True
    try:
        ok, failed = await _mark_all(query, fixer, items)
    finally:
        _running = False
    # Счётчик профиля уменьшает сам `mark_chat_as_read` — на каждый прочитанный чат.
    if failed:
        text = l10n("ra_done_partial", ok=ok, total=len(items), failed=failed)
    else:
        text = l10n("ra_done", count=ok)
    await safe_edit(query.message, text, _back_markup(l10n))


async def _mark_all(query: CallbackQuery, fixer, items) -> tuple[int, int]:
    l10n = fixer.l10n
    total = len(items)
    ok = failed = 0
    last_progress = 0.0
    for index, (chat_id, title, _) in enumerate(items, start=1):
        now = time.monotonic()
        if now - last_progress >= PROGRESS_EVERY:
            last_progress = now
            await safe_edit(query.message, l10n("ra_progress", done=index - 1, total=total))
        try:
            await asyncio.to_thread(fixer.account.mark_chat_as_read, chat_id)
            ok += 1
        except Exception:
            failed += 1
            logger.exception("[read_all] Не удалось отметить прочитанным чат {} ({})", chat_id, title)
        if index < total:
            await asyncio.sleep(MARK_PAUSE)
    logger.info("[read_all] Отмечено прочитанными: {} из {} (ошибок: {})", ok, total, failed)
    return ok, failed
