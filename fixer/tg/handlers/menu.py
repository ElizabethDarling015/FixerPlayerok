"""Главное меню панели: статус аккаунта, разделы и подменю «Глобальные переключатели»."""
from __future__ import annotations

import asyncio
import json
import time
from contextlib import suppress
from pathlib import Path

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message, ReplyKeyboardRemove
from aiogram.utils.keyboard import InlineKeyboardBuilder

from ...settings import save_main_settings, STORAGE_DIR
from .deals_in_work import menu_button_text
from .common import nav_row, on_off, safe_edit

router = Router(name="menu")

#: Порядок модулей в подменю переключателей (имена совпадают с полями `ModulesSettings`).
#: Порядок кнопок в «Глобальных переключателях» (по две в ряд; «night» — своим рядом с «✏️ Текст»).
MODULE_NAMES = ("autoraise", "online", "autodelivery", "digest", "night")
#: Где в «Глобальных переключателях» стоят заглушки «➖»: после этих модулей — чтобы ряды
#: остались парами.
PLACEHOLDERS_AFTER: tuple[str, ...] = ()
#: Баланс старше этого (секунды) без «вечного онлайна» показывается с возрастом.
BALANCE_STALE_AFTER = 120
#: Кнопки рядом с тумблером модуля: «📖 Прочитать все (N)» и «🕒 ЧЧ:ММ» (время сводки).
COMPANIONS_AFTER = {"autodelivery": "read_all", "digest": "digest_time"}

#: Файл-флаг: каким чатам уже установили reply-клавиатуру (для миграции).
_KB_STATE_FILE = Path(STORAGE_DIR) / "tg_reply_keyboard.json"

# ----------------------------------------------------------------------
# Легаси reply-клавиатура «Меню» (большая кнопка под полем ввода) — демонтаж.
# Синяя кнопка «Меню» слева от поля ввода — встроенное меню бота Telegram,
# оно от reply-клавиатуры не зависит и остаётся.
# ----------------------------------------------------------------------

def _load_legacy_chats() -> set[int]:
    try:
        return {int(x) for x in json.loads(_KB_STATE_FILE.read_text(encoding="utf-8"))}
    except Exception:
        return set()

def _save_legacy_chats(chats: set[int]) -> None:
    with suppress(Exception):
        if chats:
            _KB_STATE_FILE.write_text(json.dumps(sorted(chats)), encoding="utf-8")
        else:
            _KB_STATE_FILE.unlink(missing_ok=True)

async def _delete_later(msg: Message, delay: float = 1.5) -> None:
    await asyncio.sleep(delay)
    with suppress(Exception):
        await msg.delete()

async def clear_reply_keyboard(message: Message) -> None:
    """Если в чате ещё стоит старая reply-клавиатура «Меню» — убирает её на клиенте."""
    chats = _load_legacy_chats()
    if message.chat.id not in chats:
        return
    svc = await message.answer("🧹", reply_markup=ReplyKeyboardRemove())
    asyncio.create_task(_delete_later(svc))
    chats.discard(message.chat.id)
    _save_legacy_chats(chats)

async def _migrate_legacy_reply_keyboard(bot: Bot) -> None:
    """При старте бота убирает старую reply-клавиатуру «Меню» во всех помеченных чатах."""
    chats = _load_legacy_chats()
    if not chats:
        return
    left: set[int] = set()
    for chat_id in chats:
        try:
            svc = await bot.send_message(chat_id, "🧹", reply_markup=ReplyKeyboardRemove())
            asyncio.create_task(_delete_later(svc))
        except Exception:  # напр. чат заблокирован — дочистим при следующем /start
            left.add(chat_id)
    _save_legacy_chats(left)

router.startup.register(_migrate_legacy_reply_keyboard)

async def is_reply_menu_button(message: Message, state: FSMContext, fixer) -> bool:
    """Фильтр: текст совпадает с кнопкой «Меню» и не идёт FSM-диалог."""
    if await state.get_state() is not None:
        return False
    return (message.text or "").strip() == fixer.l10n("btn_reply_menu")

def build_main_menu(fixer) -> tuple[str, object]:
    l10n = fixer.l10n
    account = fixer.account
    profile = getattr(account, "profile", None)
    balance = profile.balance.format_balance(detailed=True) if profile is not None and profile.balance is not None else "?"
    age = balance_age_text(fixer)
    if age and balance != "?":
        balance = l10n("menu_balance_aged", balance=balance, age=age)

    # --- Считаем непрочитанные сообщения ---
    unread_count = 0
    if profile is not None and getattr(profile, "unread_chats_counter", None) is not None:
        unread_count = profile.unread_chats_counter
    # ------------------------------------------

    text = l10n(
        "menu_title",
        username=account.username if account is not None else "?",
        balance=balance,
        unread_messages=unread_count,
        uptime=fixer.uptime,
    )

    # Добавляем строку подключения после первой строки (заголовка)
    conn = "🟢 Online" if fixer.playerok_connected else "🔴 Offline"
    conn_line = f"🔌 Подключение: {conn}"
    head, sep, tail = text.partition("\n")
    text = head + "\n" + conn_line + sep + tail

    # Пустая строка между блоками «аккаунт/баланс» и «сообщения/аптайм»
    text = text.replace("\n📩", "\n\n📩")

    builder = InlineKeyboardBuilder()
    # Ряд 1: Чаты с покупателями + Сделки в работе (с числом, если они есть)
    builder.button(text=l10n("btn_chats"), callback_data="chats")
    builder.button(text=menu_button_text(fixer), callback_data="dw")
    # Ряд 2: заготовки будущих разделов
    builder.button(text=l10n("btn_items"), callback_data="it")
    builder.button(text=l10n("btn_last_deals"), callback_data="last_deals")
    # Ряд 3: Автовыдача + вывод средств (чёрный список — в «Настройках»)
    builder.button(text=l10n("menu_section_autodelivery"), callback_data="ad")
    builder.button(text=l10n("btn_withdraw"), callback_data="wd")
    # Ряд 4: Автоподнятие + Модули (плагины из папки plugins/); профиль — в «Настройках»
    builder.button(text=l10n("menu_section_autoraise"), callback_data="up")
    builder.button(text=l10n("menu_section_plugins"), callback_data="pl")
    # Ряд 5: Статистика (со сводкой дня) + Настройки
    builder.button(text=l10n("menu_section_stats"), callback_data="st")
    builder.button(text=l10n("menu_section_settings"), callback_data="sys")
    builder.adjust(2, 2, 2, 2, 2)
    return text, builder.as_markup()

def balance_age_text(fixer) -> str | None:
    """«15 мин назад» — если «вечный онлайн» выключен и баланс давно не обновлялся, иначе None.

    Без «вечного онлайна» бот не запрашивает баланс в фоне (запрос ставит статус «в сети»):
    баланс обновляется при старте и в разделах «💳 Баланс», «💸 Вывод», «Пополнение»."""
    if getattr(fixer.settings.modules, "online", True):
        return None
    updated = getattr(getattr(fixer, "account", None), "balance_updated_at", None)
    if not isinstance(updated, (int, float)):
        return None
    seconds = time.time() - updated
    if seconds < BALANCE_STALE_AFTER:
        return None
    minutes = int(seconds // 60)
    if minutes < 60:
        return fixer.l10n("age_minutes", n=minutes)
    hours = minutes // 60
    if hours < 48:
        return fixer.l10n("age_hours", n=hours)
    return fixer.l10n("age_days", n=hours // 24)


def unread_chats_count(fixer) -> int:
    """Сколько чатов с непрочитанным — счётчик профиля Playerok (обновляется каждый цикл опроса:
    запросом профиля или, без «вечного онлайна», по снимку чатов из WebSocket)."""
    account = getattr(fixer, "account", None)
    profile = getattr(account, "profile", None) if account is not None else None
    count = getattr(profile, "unread_chats_counter", None) if profile is not None else None
    return count if isinstance(count, int) and count > 0 else 0

def read_all_button_text(fixer) -> str:
    """«📖 Прочитать все (7)»; без числа, если непрочитанных нет."""
    count = unread_chats_count(fixer)
    if count:
        return fixer.l10n("gl_btn_read_all_n", count=count)
    return fixer.l10n("gl_btn_read_all")

def build_toggles_menu(fixer) -> tuple[str, object]:
    """Подменю «Глобальные переключатели»: тумблеры всех модулей."""
    l10n = fixer.l10n
    builder = InlineKeyboardBuilder()
    for name in MODULE_NAMES:
        if name == "night":
            continue  # своим рядом — вместе с кнопкой текста
        enabled = getattr(fixer.settings.modules, name)
        builder.button(text=f"{on_off(l10n, enabled)} {l10n('module_' + name)}", callback_data=f"mod:{name}")
        if name in PLACEHOLDERS_AFTER:
            builder.button(text=l10n("gl_placeholder"), callback_data="noop")
        companion = COMPANIONS_AFTER.get(name)
        if companion == "read_all":
            builder.button(text=read_all_button_text(fixer), callback_data="ra")
        elif companion == "digest_time":
            builder.button(text=l10n("dg_btn_time", time=fixer.settings.digest.time), callback_data="dg:time")
    builder.adjust(2)
    builder.row(
        InlineKeyboardButton(text=f"{on_off(l10n, fixer.settings.modules.night)} {l10n('module_night')}",
                             callback_data="mod:night"),
        InlineKeyboardButton(text=l10n("night_btn_text"), callback_data="night:text"),
    )
    builder.row(*nav_row(l10n, "sys"))
    return l10n("gl_title"), builder.as_markup()

@router.message(CommandStart())
async def cmd_start(message: Message, fixer, state: FSMContext) -> None:
    """/start — удаляет сообщение с командой и открывает главное меню; заодно завершает режим «живой диалог»."""
    await state.clear()
    await clear_reply_keyboard(message)
    
    # 1. Удаляем твое сообщение с командой /start
    try:
        await message.delete()
    except Exception:
        # Если удалить не удалось (например, в групповом чате не хватает прав) —
        # просто игнорируем ошибку, чтобы бот продолжил работу.
        pass
        
    # 2. Отправляем главное меню (как обычно)
    text, markup = build_main_menu(fixer)
    await message.answer(text, reply_markup=markup)

@router.message(Command("menu"))
@router.message(is_reply_menu_button)
async def cmd_menu(message: Message, fixer, state: FSMContext) -> None:
    """/menu или текст «Меню» — открывает главное меню."""
    await state.clear()
    await clear_reply_keyboard(message)
    text, markup = build_main_menu(fixer)
    await message.answer(text, reply_markup=markup)

@router.callback_query(F.data == "menu")
async def cb_menu(query: CallbackQuery, fixer) -> None:
    text, markup = build_main_menu(fixer)
    await safe_edit(query.message, text, markup)
    await query.answer()

@router.callback_query(F.data.startswith("mod:"))
async def cb_toggle_module(query: CallbackQuery, fixer) -> None:
    name = query.data.split(":", 1)[1]
    if name not in MODULE_NAMES:
        await query.answer()
        return
    l10n = fixer.l10n
    was_enabled = getattr(fixer.settings.modules, name)
    setattr(fixer.settings.modules, name, not was_enabled)
    save_main_settings(fixer.settings)
    await query.answer(l10n("module_toggled_off" if was_enabled else "module_toggled_on",
                            module=l10n("module_" + name)))
    text, markup = build_toggles_menu(fixer)
    await safe_edit(query.message, text, markup)

# ----------------------------------------------------------------------
# Глобальные переключатели
# ----------------------------------------------------------------------

@router.callback_query(F.data == "gl")
async def cb_toggles_menu(query: CallbackQuery, fixer) -> None:
    """Открывает подменю «Глобальные переключатели»."""
    text, markup = build_toggles_menu(fixer)
    await safe_edit(query.message, text, markup)
    await query.answer()

@router.callback_query(F.data == "noop")
async def cb_noop(query: CallbackQuery) -> None:
    """Кнопка-индикатор страницы «2/5» — никуда не ведёт."""
    await query.answer()

@router.callback_query(F.data == "close")
async def cb_close(query: CallbackQuery, fixer) -> None:
    """Удаляет сообщение. Telegram разрешает боту удалять только сообщения моложе 48 часов —
    старое (например, давно открытое меню) вместо этого сворачиваем: без кнопок, одна строка."""
    try:
        await query.message.delete()
    except TelegramBadRequest:
        with suppress(TelegramBadRequest):
            if query.message.photo or query.message.caption is not None:
                await query.message.edit_caption(caption=fixer.l10n("menu_closed"), reply_markup=None)
            else:
                await query.message.edit_text(fixer.l10n("menu_closed"), reply_markup=None)
    with suppress(Exception):
        await query.answer()

@router.callback_query(F.data == "fsm:cancel")
async def cb_fsm_cancel(query: CallbackQuery, state: FSMContext, fixer) -> None:
    await state.clear()
    await safe_edit(query.message, fixer.l10n("cancelled"))
    await query.answer()

@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext, fixer) -> None:
    await state.clear()
    await message.answer(fixer.l10n("cancelled"))

