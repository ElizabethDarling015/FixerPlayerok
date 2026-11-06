"""Раздел «Чаты с покупателями»: список с пагинацией, история, живой диалог, картинки.

Порт UX чатов из playerok-universal, адаптированный под архитектуру Fixer.
"""
from __future__ import annotations

import asyncio
import html
import json
import math
import re
import time
from contextlib import suppress
from datetime import datetime

from aiogram import F, Router
from aiogram.dispatcher.middlewares.base import BaseMiddleware
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from loguru import logger
from string import Template
from types import SimpleNamespace

from playerokapi import parser
from playerokapi.common.exceptions import PersistedQueryNotFoundError, RequestPlayerokError

from .. import chat_kinds
from ..reactions import deliver, precheck
from .common import nav_row, safe_edit

router = Router(name="chats")

#: Размеры страниц.
CHATS_PER_PAGE = 6
#: Сколько чатов просить у Playerok за запрос при сборке страницы списка.
CHATS_FETCH_CHUNK = 24
#: Предел запросов на одно открытие страницы (защита от зацикливания курсора).
CHATS_FETCH_MAX_REQUESTS = 10
#: Метка закреплённых чатов (поддержка и уведомления площадки) в списке.
PIN_MARK = " 📌"
MESSAGES_LIMIT = 24      # серверный лимит chatMessages — не более 24 за запрос
MESSAGES_PER_PAGE = 8
#: Прочерк между сообщениями в окне чата.
CHAT_SEPARATOR = "━━━━━━━━━━━━━━━━━━━━"
QUICK_PREFIX = "!!"
#: Сколько секунд ждать ответа Playerok на «Прочитано» до перехода в фоновое ожидание.
#: Дольше тянуть нельзя: Telegram перестаёт принимать ответ на нажатие кнопки
#: («query is too old»), и алерт просто не показался бы.
READ_SOFT_TIMEOUT = 8.0
#: Фоновые задачи, дожидающиеся запоздалого ответа Playerok. Ссылки храним,
#: иначе asyncio может собрать незавершённую задачу сборщиком мусора.
_background_tasks: set[asyncio.Task] = set()

#: Системные маркеры Playerok → человекочитаемый вид (как в universal).
_SYSTEM_MARKERS = {
    "{{ITEM_PAID}}": "🛒 Сделка оплачена",
    "{{ITEM_SENT}}": "📦 Товар отправлен",
    "{{DEAL_CONFIRMED}}": "🤝 Сделка подтверждена",
    "{{DEAL_CONFIRMED_AUTOMATICALLY}}": "🤝 Подтверждено автоматически",
    "{{DEAL_ROLLED_BACK}}": "↩️ Оформлен возврат",
    "{{DEAL_HAS_PROBLEM}}": "⚠️ Проблема в сделке",
    "{{DEAL_PROBLEM_RESOLVED}}": "✅ Проблема решена",
}

#: Seller-безопасный хэш persisted-запроса chatMessages — тот же, что в universal.
_CHAT_MESSAGES_HASH = "9b4e264ff1b20e0fd3929afe023dee8f50affc02b85f80cb4b3dc1516ecfbaa0"

#: Заголовки, которые universal добавляет к этому запросу.
_CHAT_MESSAGES_HEADERS = {
    "accept": "*/*",
    "apollographql-client-name": "web",
    "apollo-require-preflight": "true",
    "x-apollo-operation-name": "chatMessages",
}


class ChatReply(StatesGroup):
    message = State()


#: Кнопки внутри открытого чата («Прочитано», «Обновить», листание): режим диалога не прерывают.
_IN_CHAT_PREFIXES = ("chat:read:", "chat:view:", "chat:page:")


class ChatModeGuard(BaseMiddleware):
    """Режим «живой диалог» заканчивается, когда вы уходите из чата: любая кнопка, кроме
    кнопок самого чата и «Закрыть» под уведомлениями."""

    async def __call__(self, handler, event: CallbackQuery, data: dict):
        state: FSMContext = data["state"]
        current = await state.get_state()
        data_ = event.data or ""
        keep = data_ == "close" or data_.startswith(_IN_CHAT_PREFIXES)
        if current is not None and current.startswith("ChatReply:") and not keep:
            await state.clear()
            logger.debug("[chats] Режим живого диалога завершён (навигация: {})", event.data)
        return await handler(event, data)


def setup_chat_mode_guard(dispatcher) -> None:
    dispatcher.callback_query.outer_middleware(ChatModeGuard())


# ----------------------------------------------------------------------
# Запросы к Playerok (в потоке, чтобы не блокировать event loop)
# ----------------------------------------------------------------------

def collect_regular_chats(account, skip_ids, need: int, skipped: dict | None = None) -> tuple[list, bool]:
    """Первые `need` чатов без закреплённых (`skip_ids`) в порядке Playerok.

    Возвращает (чаты, есть_ли_ещё). Раньше страница = 6 чатов от Playerok минус закреплённые,
    поэтому на страницах, где попадались поддержка или уведомления, кнопок было 5 и меньше.
    """
    found: list = []
    seen: set = set()
    cursor = None
    for _ in range(CHATS_FETCH_MAX_REQUESTS):
        page = account.get_chats(count=CHATS_FETCH_CHUNK, after_cursor=cursor)
        for c in (getattr(page, "chats", None) or []):
            if c is None or c.id in seen:
                continue
            if c.id in skip_ids:
                if skipped is not None:
                    skipped[c.id] = c
                continue
            seen.add(c.id)
            found.append(c)
        info = getattr(page, "page_info", None)
        next_cursor = getattr(info, "end_cursor", None)
        server_has_more = bool(getattr(info, "has_next_page", False)) and bool(next_cursor) and next_cursor != cursor
        if len(found) > need:
            return found[:need], True
        if not server_has_more:
            return found, False
        cursor = next_cursor
    return found[:need], len(found) > need


async def _get_chats_page(fixer, page: int, skip_ids, skipped: dict | None = None) -> tuple[list, bool]:
    """Чаты страницы `page` (по `CHATS_PER_PAGE` без закреплённых) и есть ли следующая."""
    need = (page + 1) * CHATS_PER_PAGE
    chats, has_more = await asyncio.to_thread(collect_regular_chats, fixer.account, set(skip_ids), need, skipped)
    return chats[page * CHATS_PER_PAGE:need], has_more

async def _get_chat(fixer, chat_id):
    return await asyncio.to_thread(fixer.account.get_chat, chat_id)

async def _get_messages(fixer, chat_id):
    return await asyncio.to_thread(_fetch_messages_sync, fixer.account, chat_id)

def _fetch_messages_sync(account, chat_id: str, count: int = MESSAGES_LIMIT):
    """История чата: штатный запрос проекта, при 403 — seller-безопасный запрос universal."""
    count = min(count, 24)  # Playerok отдаёт FORBIDDEN при first > 24
    try:
        return account.get_chat_messages(chat_id, count=count)
    except (RequestPlayerokError, PersistedQueryNotFoundError):
        logger.warning(
            "[chats] штатный chatMessages отклонён — пробую seller-безопасный запрос universal…"
        )
    payload = {
        "operationName": "chatMessages",
        "variables": json.dumps(
            {
                "pagination": {"first": count, "after": None},
                "filter": {"chatId": chat_id},
                "hasSupportAccess": False,
                "showForbiddenImage": True,
            },
            separators=(",", ":"),
        ),
        "extensions": json.dumps(
            {"persistedQuery": {"version": 1, "sha256Hash": _CHAT_MESSAGES_HASH}},
            separators=(",", ":"),
        ),
    }
    response = account.request(
        "get", payload=payload, headers=_CHAT_MESSAGES_HEADERS, idempotent=True
    )
    data = (response.json() or {}).get("data") or {}
    return parser.chat_message_list(data.get("chatMessages"))


# ----------------------------------------------------------------------
# Вспомогательное
# ----------------------------------------------------------------------

async def _safe_answer(query: CallbackQuery, *args, **kwargs) -> None:
    """Отвечает на callback, глотая 'query is too old' и повторные ответы."""
    with suppress(Exception):
        await query.answer(*args, **kwargs)

async def _require_online(fixer, query: CallbackQuery) -> bool:
    """Offline-режим: предупреждающий алерт + лог, раздел недоступен."""
    if fixer.account is not None:
        return True
    logger.warning("[chats] Раздел недоступен: Playerok не подключён (offline mode)")
    await _safe_answer(
        query,
        "⚠️ Playerok не подключён.\nРаздел «Чаты» доступен в онлайн-режиме.",
        show_alert=True,
    )
    return False

def _other_user(fixer, chat):
    """Покупатель в чате: не продавец и не сотрудник Playerok (``None`` для поддержки/уведомлений).

    Раньше при отсутствии собеседника возвращался первый участник — то есть сам продавец,
    отсюда «Bez Limit» вместо чата уведомлений."""
    return chat_kinds.counterpart(chat, getattr(fixer.account, "id", None))

def is_quick_command(text: str | None) -> bool:
    """Сообщение продавца начинается с ``!!`` — это быстрая команда (известная или нет)."""
    return bool(text) and text.strip().startswith(QUICK_PREFIX)


def _match_quick_command(fixer, text: str) -> tuple[str, str] | None:
    """Распознаёт быструю команду продавца: текст начинается с ``!!``, после маркера (пробелы
    не важны) — имя команды автоответчика без ведущих ``!``, регистр не важен. После имени
    может идти пояснение через пробел («!!цена на аккаунт»), но не продолжение слова
    («!!приветик» — не «!!привет»). Если подходят несколько — самая длинная.
    Возвращает ``(команда, шаблон_ответа)`` или ``None``."""
    if not is_quick_command(text):
        return None
    rest = " ".join(text.strip()[len(QUICK_PREFIX):].split()).lower()
    best = None
    for command, response in fixer.autoresponse_config.commands.items():
        name = " ".join(command.lstrip("!").split()).lower()
        if name and (rest == name or rest.startswith(name + " ")):
            if best is None or len(name) > len(best[2]):
                best = (command, response, name)
    return (best[0], best[1]) if best else None


def quick_commands_list(fixer) -> str:
    """«!!привет, !!цена» — для подсказки при опечатке в команде."""
    names = ["!!" + " ".join(c.lstrip("!").split()) for c in fixer.autoresponse_config.commands]
    return ", ".join(html.escape(n) for n in sorted(names, key=str.lower)) or "—"


async def reject_unknown_command(message, fixer) -> None:
    """«!!…» без такой команды: покупателю ничего не уходит — 🤷 и подсказка со списком."""
    from ..reactions import WRONG_CHAT, _mark
    await _mark(message, WRONG_CHAT)
    builder = InlineKeyboardBuilder()
    builder.button(text=fixer.l10n("btn_close"), callback_data="close")
    with suppress(Exception):
        await message.reply(fixer.l10n("quick_unknown", text=html.escape(message.text.strip()[:60]),
                                       commands=quick_commands_list(fixer)),
                            reply_markup=builder.as_markup())


def _format_quick_response(template: str, username: str, chat_id: str) -> str:
    """Подставляет $username/$chat_id/$date/$time в текст быстрой команды."""
    now = datetime.now()
    return Template(template).safe_substitute(
        username=username,
        chat_id=chat_id,
        date=now.strftime("%d.%m.%Y"),
        time=now.strftime("%H:%M"),
    )

_URL_RE = re.compile(r"(https?://[^\s<>\"]+)")


def mono_links(escaped_text: str) -> str:
    """Ссылки в (уже экранированном) тексте — моноширинным: копируются нажатием,
    и Telegram не делает из них превью-карточку."""
    return _URL_RE.sub(r"<code>\1</code>", escaped_text)


def _fmt_time(iso_dt: str | None) -> str:
    """ISO-время Playerok (UTC) → локальное: сегодня — ЧЧ:ММ, старше — ДД.ММ ЧЧ:ММ."""
    if not iso_dt:
        return ""
    try:
        raw = iso_dt[:-1] + "+00:00" if iso_dt.endswith("Z") else iso_dt
        dt = datetime.fromisoformat(raw).astimezone()
        if dt.date() == datetime.now().astimezone().date():
            return dt.strftime("%H:%M")
        return dt.strftime("%d.%m %H:%M")
    except Exception:
        return ""


# ----------------------------------------------------------------------
# Построение экранов
# ----------------------------------------------------------------------

def pinned_chat_ids(fixer) -> list[str]:
    """ID чатов, закреплённых вверху списка: поддержка и уведомления площадки (из профиля)."""
    profile = getattr(fixer.account, "profile", None)
    ids = [getattr(profile, "support_chat_id", None), getattr(profile, "system_chat_id", None)]
    return [cid for cid in ids if cid]


def build_chats_list(fixer, chat_list, page: int, has_next: bool, pinned=()) -> tuple[str, object]:
    """Список чатов. `pinned` — закреплённые чаты (только на первой странице); из обычного
    списка они убираются на всех страницах, остальные идут как отдаёт Playerok (по активности)."""
    l10n = fixer.l10n
    text = l10n("chats_title")
    builder = InlineKeyboardBuilder()

    pinned_ids = set(pinned_chat_ids(fixer)) | {c.id for c in pinned}
    regular = [c for c in (chat_list.chats if chat_list and chat_list.chats else []) if c.id not in pinned_ids]
    visible = list(pinned) + regular

    if not visible:
        text += "\n\n" + l10n("chats_empty")
    else:
        def button(chat, title: str) -> InlineKeyboardButton:
            unread = chat.unread_messages_counter or 0
            badge = f" 🔸{unread}" if unread > 0 else ""
            return InlineKeyboardButton(text=f"{title}{badge}", callback_data=f"chat:view:{chat.id}")

        # Поддержка и уведомления — одним рядом, короткими подписями.
        short = {chat_kinds.SUPPORT: chat_kinds.SUPPORT_SHORT, chat_kinds.SYSTEM: chat_kinds.SYSTEM_SHORT}
        pinned_row = []
        for chat in pinned:
            kind = chat_kinds.chat_kind(chat, fixer.account)
            title = short.get(kind) or chat_kinds.chat_title(chat, fixer.account)
            pinned_row.append(button(chat, title + PIN_MARK))
        if pinned_row:
            builder.row(*pinned_row)
        for chat in regular:
            builder.row(button(chat, chat_kinds.chat_title(chat, fixer.account)))

        nav = []
        if page > 0:
            nav.append(InlineKeyboardButton(text=l10n("chats_btn_prev_page"), callback_data=f"chats:{page - 1}"))
        if has_next:
            nav.append(InlineKeyboardButton(text=l10n("chats_btn_next_page"), callback_data=f"chats:{page + 1}"))
        if nav:
            builder.row(*nav)

    builder.row(*nav_row(l10n))
    return text, builder.as_markup()


#: Лимит Telegram на текст сообщения — в UTF-16 символах, после разбора HTML-разметки.
TG_TEXT_LIMIT = 4096
#: Сколько из лимита отдаётся под сообщения страницы: остальное — заголовок, «Стр. N/M»,
#: подсказка и прочерки (с запасом).
PAGE_TEXT_BUDGET = 3700
TRUNCATED_MARK = "…\n<i>(сообщение обрезано — полностью на Playerok)</i>"


def _visible_len(html_text: str) -> int:
    """Длина текста так, как её считает Telegram: без тегов, сущности раскрыты, UTF-16."""
    plain = html.unescape(re.sub(r"<[^>]+>", "", html_text))
    return len(plain.encode("utf-16-le")) // 2


def _message_body(msg, kind) -> tuple[str, list[str]]:
    """Текст сообщения (HTML) и ссылки на его картинки."""
    urls: list[str] = []
    if msg.text and msg.text in _SYSTEM_MARKERS:
        return f"<i>{_SYSTEM_MARKERS[msg.text]}</i>", urls
    if msg.text:
        return mono_links(html.escape(html.unescape(msg.text))), urls
    if msg.images or msg.file:
        # Одна картинка у Playerok приходит и в `images`, и в `file` (с разными ссылками) —
        # раньше бот присылал её дважды. Берём `images`, а `file` — только если их нет.
        urls = [getattr(img, "url", None) for img in (msg.images or [])]
        urls = [u for u in urls if u] or [u for u in [getattr(msg.file, "url", None)] if u]
        return "<i>(изображение)</i>", urls
    if chat_kinds.staff_event(msg):
        who = html.escape(chat_kinds.staff_display_name(msg))
        if chat_kinds.staff_event(msg) == "CHAT_STARTED":
            return f"<i>👀 Смотрим чат… ({who})</i>", urls
        return f"<i>✅ Чат завершён ({who})</i>", urls
    if msg.event:
        return f"<i>(системное событие: {html.escape(str(msg.event))})</i>", urls
    return "<i>(пустое сообщение)</i>", urls


def _wrap_message(msg, kind, username, account_id, msg_text: str) -> str:
    """Блок сообщения: отправитель, время, текст и прикреплённый лот."""
    time_str = _fmt_time(msg.created_at)
    # Лот, прикреплённый к сообщению: название жирным + ссылка моноширинным.
    lot = getattr(msg, "item", None)
    lot_slug = getattr(lot, "slug", None) if lot is not None else None
    if lot_slug:
        lot_url = f"https://playerok.com/products/{lot_slug}"
        lot_name = html.escape(getattr(lot, "name", None) or lot_slug)
        msg_text += f'\n🛍 <b>{lot_name}</b>\n<a href="{lot_url}"><code>{lot_url}</code></a>'

    if msg.user and msg.user.id == account_id:
        return f"👤 <b>Вы</b> ({time_str}):\n{msg_text}"
    if chat_kinds.staff_event(msg):
        return f"{msg_text} ({time_str})"
    if chat_kinds.is_staff_message(msg):
        sender = html.escape(chat_kinds.staff_display_name(msg))
        return f"🛟 <b>{sender}</b> ({time_str}):\n{msg_text}"
    if msg.user is None and kind != chat_kinds.PM:
        sender = chat_kinds.SUPPORT_BOT if kind == chat_kinds.SUPPORT else chat_kinds.SYSTEM_SENDER
        return f"<b>{html.escape(sender)}</b> ({time_str}):\n{msg_text}"
    sender = html.escape(msg.user.username) if msg.user and msg.user.username else html.escape(username)
    return f"🛒 <b>{sender}</b> ({time_str}):\n{msg_text}"


def _render_message(fixer, kind, username, account_id, msg) -> tuple[str, list[str]]:
    """Блок одного сообщения. Слишком длинное (больше страницы) обрезается: текст режется
    до HTML-экранирования, чтобы не разорвать тег или сущность."""
    body, urls = _message_body(msg, kind)
    block = _wrap_message(msg, kind, username, account_id, body)
    excess = _visible_len(block) - PAGE_TEXT_BUDGET
    if excess > 0 and msg.text and msg.text not in _SYSTEM_MARKERS:
        raw = html.unescape(msg.text)
        keep = max(0, len(raw) - excess - _visible_len(TRUNCATED_MARK) - 20)
        while True:
            body = mono_links(html.escape(raw[:keep].rstrip())) + TRUNCATED_MARK
            block = _wrap_message(msg, kind, username, account_id, body)
            if _visible_len(block) <= PAGE_TEXT_BUDGET or keep == 0:
                break
            keep = max(0, keep - 100)
    return block, urls


def _split_pages(rendered: list) -> list[list]:
    """Страницы истории: не больше `MESSAGES_PER_PAGE` сообщений и не длиннее
    `PAGE_TEXT_BUDGET` (иначе Telegram отклонит экран целиком — так «Уведомления»
    с длинными сообщениями модерации не открывались). Набираются от новых к старым,
    чтобы последняя страница (открывается первой) была полной; страница 0 — самая старая."""
    sep_len = _visible_len(CHAT_SEPARATOR) + 2
    pages: list[list] = []
    current: list = []
    size = 0
    for item in reversed(rendered):
        length = _visible_len(item[0]) + sep_len
        if current and (len(current) >= MESSAGES_PER_PAGE or size + length > PAGE_TEXT_BUDGET):
            pages.append(current)
            current, size = [], 0
        current.insert(0, item)
        size += length
    if current:
        pages.append(current)
    pages.reverse()
    return pages


def build_chat_view(fixer, chat, messages, page: int | None) -> tuple[str, object, list[str]]:
    l10n = fixer.l10n
    account_id = fixer.account.id

    kind = chat_kinds.chat_kind(chat, fixer.account)
    other = _other_user(fixer, chat)
    username = other.username if other and other.username else "Unknown"

    if kind == chat_kinds.PM:
        header = l10n("chats_view_title", username=html.escape(username))
    else:
        title = chat_kinds.SUPPORT_TITLE if kind == chat_kinds.SUPPORT else chat_kinds.SYSTEM_TITLE
        header = f"💬 <b>{html.escape(title)}</b>"

    if messages is None:
        blocks = ["<i>⚠️ История недоступна (Playerok ограничил запрос).</i>"]
        photo_urls: list[str] = []
        pages = 1
        page = 0
    else:
        sorted_msgs = sorted(
            (messages.messages if messages and messages.messages else []),
            key=lambda m: m.created_at or "",
        )
        rendered = [_render_message(fixer, kind, username, account_id, msg) for msg in sorted_msgs]
        page_list = _split_pages(rendered)
        pages = max(1, len(page_list))
        if page is None:
            page = pages - 1
        page = min(max(page, 0), pages - 1)
        chunk = page_list[page] if page_list else []
        blocks = [block for block, _ in chunk] or ["<i>Сообщений пока нет.</i>"]
        photo_urls = []
        for _, urls in chunk:
            for url in urls:
                if url not in photo_urls:
                    photo_urls.append(url)

    footer = []
    if pages > 1:
        footer.append(f"<i>📄 Стр. {page + 1}/{pages}</i>")
    footer.append(l10n("chats_hint"))
    separator = "\n" + CHAT_SEPARATOR + "\n"
    text = header + "\n" + separator.join(blocks) + separator + "\n".join(footer)

    builder = InlineKeyboardBuilder()
    if pages > 1:
        row = []
        if page > 0:
            row.append(InlineKeyboardButton(text=l10n("chats_btn_older"), callback_data=f"chat:page:{chat.id}:{page - 1}"))
        if page < pages - 1:
            row.append(InlineKeyboardButton(text=l10n("chats_btn_newer"), callback_data=f"chat:page:{chat.id}:{page + 1}"))
        builder.row(*row)
    builder.row(
        InlineKeyboardButton(text=l10n("chats_btn_read"), callback_data=f"chat:read:{chat.id}"),
        InlineKeyboardButton(text=l10n("chats_btn_refresh"), callback_data=f"chat:view:{chat.id}"),
    )
    builder.row(
        InlineKeyboardButton(text="⬅️ В чаты", callback_data="chats"),
        *nav_row(l10n),
    )
    return text, builder.as_markup(), photo_urls


#: Сколько чатов списка просмотреть, если Playerok не отдал чат по ID.
CHAT_FALLBACK_SCAN = 48


def _find_chat_in_list(account, chat_id: str):
    """Чат из списка чатов (там другой запрос — без вложенных лотов сделок)."""
    cursor = None
    seen = 0
    while seen < CHAT_FALLBACK_SCAN:
        page = account.get_chats(count=CHATS_FETCH_CHUNK, after_cursor=cursor)
        chats = getattr(page, "chats", None) or []
        for c in chats:
            if c is not None and c.id == chat_id:
                return c
        seen += len(chats)
        info = getattr(page, "page_info", None)
        next_cursor = getattr(info, "end_cursor", None)
        if not chats or not getattr(info, "has_next_page", False) or not next_cursor or next_cursor == cursor:
            return None
        cursor = next_cursor
    return None


#: Чаты, на которые Playerok ответил ошибкой: ID → когда. 404 бывает временным — у свежей
#: сделки в первые минуты после оплаты (проверено 06.11: тот же чат на следующий день
#: отдаётся целиком), поэтому чат пропускается только `BROKEN_CHAT_TTL` секунд.
_BROKEN_CHATS: dict[str, float] = {}
BROKEN_CHAT_TTL = 300


def _pinned_stub(chat_id: str, unread=None):
    """Поддержка/уведомления без запроса: вид чата узнаётся по ID из профиля."""
    return SimpleNamespace(id=chat_id, type=None, users=[], deals=[], unread_messages_counter=unread)


async def _try_get_chat(fixer, chat_id: str):
    """Запрос `chat` или `None`, если Playerok его не отдаёт (такие чаты запоминаются)."""
    failed_at = _BROKEN_CHATS.get(chat_id)
    if failed_at is not None and time.monotonic() - failed_at < BROKEN_CHAT_TTL:
        return None
    try:
        chat = await _get_chat(fixer, chat_id)
        _BROKEN_CHATS.pop(chat_id, None)
        return chat
    except RequestPlayerokError as exc:
        _BROKEN_CHATS[chat_id] = time.monotonic()
        logger.warning("[chats] Playerok не отдал чат {} ({}) — {} мин без этого запроса",
                       chat_id, exc, BROKEN_CHAT_TTL // 60)
    except Exception as exc:
        logger.warning("[chats] Чат {} не загрузился: {}", chat_id, exc)
    return None


async def _get_chat_for_view(fixer, chat_id: str, messages, chat=None):
    """Чат для экрана переписки. Запрос `chat` у Playerok падает с 404 («не удалось найти
    запись»), если в чате есть сделка, чей лот уже удалён: вместе с чатом запрашиваются лоты
    его сделок. У чата уведомлений таких сделок полно. Тогда чат берётся из списка чатов,
    а если его там нет — собеседник восстанавливается по авторам сообщений.

    Поддержке и уведомлениям сам чат не нужен (собеседника нет, вид — по ID из профиля)."""
    if chat_id in pinned_chat_ids(fixer):
        return _pinned_stub(chat_id)
    if chat is None:
        chat = await _try_get_chat(fixer, chat_id)
    if chat is not None:
        return chat
    try:
        chat = await asyncio.to_thread(_find_chat_in_list, fixer.account, chat_id)
        if chat is not None:
            return chat
    except Exception as exc:
        logger.warning("[chats] Список чатов тоже недоступен: {}", exc)
    users: list = []
    for msg in (getattr(messages, "messages", None) or []):
        user = getattr(msg, "user", None)
        if user is not None and getattr(user, "id", None) not in {getattr(u, "id", None) for u in users}:
            users.append(user)
    return SimpleNamespace(id=chat_id, type=None, users=users, deals=[])


async def _render_chat_view(query: CallbackQuery, fixer, chat_id: str, page: int | None) -> None:
    async def load_messages():
        try:
            return await _get_messages(fixer, chat_id)
        except Exception:
            logger.warning("[chats] История чата {} недоступна — показываю без истории", chat_id)
            return None

    async def load_chat():
        if chat_id in pinned_chat_ids(fixer):
            return None
        return await _try_get_chat(fixer, chat_id)

    # Сообщения и чат — параллельно: раньше экран ждал два запроса подряд.
    messages, chat = await asyncio.gather(load_messages(), load_chat())
    chat = await _get_chat_for_view(fixer, chat_id, messages, chat)
    text, markup, photo_urls = build_chat_view(fixer, chat, messages, page)
    await safe_edit(query.message, text, markup)
    # Фото покупателя — отдельными сообщениями с «❌ Закрыть» (кнопка удаляет само фото).
    close = InlineKeyboardBuilder()
    close.button(text=fixer.l10n("btn_close"), callback_data="close")
    for url in photo_urls[:2]:
        with suppress(Exception):
            await query.message.answer_photo(photo=url, reply_markup=close.as_markup())


# ----------------------------------------------------------------------
# Хендлеры
# ----------------------------------------------------------------------

@router.callback_query(F.data.regexp(r"^chats(:\d+)?$"))
async def cb_chats_list(query: CallbackQuery, fixer) -> None:
    """Список чатов с пагинацией — при каждом нажатии свежий запрос к серверу."""
    if not await _require_online(fixer, query):
        return
    await _safe_answer(query)
    page = int(query.data.split(":", 1)[1]) if ":" in query.data else 0
    try:
        seen_pinned: dict = {}
        chats, has_next = await _get_chats_page(fixer, page, pinned_chat_ids(fixer), seen_pinned)
        chat_list = SimpleNamespace(chats=chats)
        pinned = []
        if page == 0:
            # Поддержка и уведомления: из того же списка чатов (с бейджем непрочитанных),
            # а если их там нет — кнопка всё равно есть. Отдельный запрос `chat` здесь не нужен:
            # у уведомлений он падает с 404, и кнопка «Уведомления» пропадала.
            for chat_id in pinned_chat_ids(fixer):
                pinned.append(seen_pinned.get(chat_id) or _pinned_stub(chat_id))
        text, markup = build_chats_list(fixer, chat_list, page, has_next, pinned)
        await safe_edit(query.message, text, markup)
    except Exception:
        logger.exception("Ошибка при получении списка чатов")

@router.callback_query(F.data.startswith("chat:view:"))
async def cb_chat_view(query: CallbackQuery, fixer, state: FSMContext) -> None:
    """Открытие чата: свежие сообщения + включение режима живого диалога."""
    if not await _require_online(fixer, query):
        return
    await _safe_answer(query)
    chat_id = query.data.split(":", 2)[2]
    try:
        await _render_chat_view(query, fixer, chat_id, None)
    except Exception:
        logger.exception("Ошибка при просмотре чата {}", chat_id)
        return
    await state.set_state(ChatReply.message)
    await state.update_data(chat_id=chat_id)

@router.callback_query(F.data.startswith("chat:page:"))
async def cb_chat_page(query: CallbackQuery, fixer, state: FSMContext) -> None:
    """Листание истории сообщений."""
    if not await _require_online(fixer, query):
        return
    await _safe_answer(query)
    _, _, chat_id, page_s = query.data.split(":", 3)
    try:
        await _render_chat_view(query, fixer, chat_id, int(page_s))
    except Exception:
        logger.exception("Ошибка при листании истории чата {}", chat_id)
        return
    await state.set_state(ChatReply.message)
    await state.update_data(chat_id=chat_id)

@router.callback_query(F.data.startswith("chat:read:"))
async def cb_chat_read(query: CallbackQuery, fixer) -> None:
    """Отметить чат прочитанным.

    Если Playerok ответил за ``READ_SOFT_TIMEOUT`` секунд — результат показывается
    алертом (окно с кнопкой «ОК»). Если нет — приходит отдельное сообщение
    «Playerok не ответил вовремя» с кнопкой «Закрыть», запрос дорабатывает в фоне,
    и когда Playerok ответит, в это же сообщение дописывается вторая строка с итогом
    и временем выполнения."""
    if not await _require_online(fixer, query):
        return
    chat_id = query.data.split(":", 2)[2]
    l10n = fixer.l10n
    started = time.monotonic()
    task = asyncio.ensure_future(asyncio.to_thread(fixer.account.mark_chat_as_read, chat_id))

    done, _ = await asyncio.wait({task}, timeout=READ_SOFT_TIMEOUT)
    if done:
        exc = task.exception()
        if exc is not None:
            logger.opt(exception=exc).error("Ошибка отметки прочитанным чата {}", chat_id)
            await _safe_answer(query, l10n("chats_read_failed"), show_alert=True)
        else:
            await _safe_answer(query, l10n("chats_read_done"), show_alert=True)
        return

    # Playerok тянет с ответом: снимаем «часики» с кнопки и переходим в фоновое ожидание.
    await _safe_answer(query)
    logger.warning(
        "[chats] Playerok не ответил на «Прочитано» за {} с (чат {}) — жду в фоне",
        READ_SOFT_TIMEOUT, chat_id,
    )
    first_line = l10n("chats_read_slow", seconds=f"{READ_SOFT_TIMEOUT:g}")
    kb = InlineKeyboardBuilder()
    kb.button(text=l10n("btn_close"), callback_data="close")
    markup = kb.as_markup()
    note: Message | None = None
    try:
        note = await query.message.answer(first_line, reply_markup=markup)
    except Exception:
        logger.exception("[chats] Не удалось отправить уведомление о долгом ответе Playerok")

    bg = asyncio.create_task(_finish_slow_read(task, note, started, chat_id, l10n, first_line, markup))
    _background_tasks.add(bg)
    bg.add_done_callback(_background_tasks.discard)


async def _finish_slow_read(task, note, started, chat_id, l10n, first_line, markup) -> None:
    """Дожидается запоздалого ответа Playerok и дописывает итог в уведомление ``note``."""
    try:
        await task
    except Exception as exc:
        elapsed = time.monotonic() - started
        logger.opt(exception=exc).error(
            "Ошибка отметки прочитанным чата {} (через {:.1f} с)", chat_id, elapsed
        )
        second_line = l10n("chats_read_late_failed", seconds=f"{elapsed:.1f}")
    else:
        elapsed = time.monotonic() - started
        logger.info("[chats] Playerok ответил на «Прочитано» через {:.1f} с (чат {})", elapsed, chat_id)
        second_line = l10n("chats_read_late_ok", seconds=f"{elapsed:.1f}")

    if note is None:
        return
    # Если уведомление уже закрыли кнопкой — редактировать нечего, ошибку глотаем.
    with suppress(Exception):
        await note.edit_text(f"{first_line}\n{second_line}", reply_markup=markup)

@router.message(ChatReply.message, F.photo)
async def on_chat_mode_photo(message: Message, state: FSMContext, fixer) -> None:
    """Фото в режиме диалога уходит покупателю как изображение."""
    chat_id = (await state.get_data()).get("chat_id")
    if not chat_id:
        await state.clear()
        return
    if not await precheck(message, fixer, chat_id):
        return
    try:
        photo = message.photo[-1]
        tg_file = await message.bot.get_file(photo.file_id)
        buf = await message.bot.download_file(tg_file.file_path)
        image = buf.read()
    except Exception:
        logger.exception("Не удалось скачать фото из Telegram для чата {}", chat_id)
        await message.answer(fixer.l10n("reply_failed", error="не удалось скачать фото из Telegram"))
        return
    await deliver(message, fixer, chat_id, None, image, check=False)

@router.message(ChatReply.message, F.text & ~F.text.startswith("/"))
async def on_chat_mode_message(message: Message, state: FSMContext, fixer) -> None:
    """Текст в режиме живого диалога отправляется покупателю (команды бота — нет).

    Быстрые команды: сообщение вида ``!!команда`` отправляет покупателю шаблонный
    текст автоответчика (с подстановкой переменных) вместо дословного."""
    chat_id = (await state.get_data()).get("chat_id")
    if not chat_id:
        await state.clear()
        return

    if not await precheck(message, fixer, chat_id):
        return
    text_to_send = message.text
    quick = _match_quick_command(fixer, message.text)
    if quick is None and is_quick_command(message.text):
        await reject_unknown_command(message, fixer)
        return
    if quick is not None:
        command, template = quick
        try:
            chat = await _get_chat_for_view(fixer, chat_id, None)
            other = _other_user(fixer, chat)
            username = other.username if other and other.username else "?"
        except Exception:
            username = "?"
        text_to_send = _format_quick_response(template, username=username, chat_id=chat_id)
        logger.info("[chats] Быстрая команда продавца {!r} → чат {}", command, chat_id)

    await deliver(message, fixer, chat_id, text_to_send, check=False)