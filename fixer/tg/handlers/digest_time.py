"""«🕒 ЧЧ:ММ» рядом со «Сводкой дня» (Глобальные переключатели): время вечерней сводки.

Нажатие → экран с текущим временем; бот ждёт новое время сообщением. Ваше сообщение
удаляется, итог или ошибка — в том же сообщении бота. Планировщик сводки сам подхватывает
новое время (без перезапуска).
"""
from __future__ import annotations

import html
import re
import time

from aiogram import F, Router
from aiogram.dispatcher.event.bases import SkipHandler
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from ...settings import save_main_settings
from .common import remember_panel, safe_edit, show_in_panel, with_error
from .menu import build_toggles_menu

router = Router(name="digest_time")

#: Сколько секунд бот ждёт новое время; позже обычные сообщения снова работают как обычно.
WAIT_SECONDS = 10 * 60

#: «20:30», «20.30», «20 30», «9:05», «20» (= 20:00).
_TIME_RE = re.compile(r"^(\d{1,2})(?:\s*[:.\s]\s*(\d{2}))?$")


class DigestTime(StatesGroup):
    time = State()


def parse_time(raw: str | None) -> str | None:
    """Время из сообщения → «ЧЧ:ММ» или None, если не похоже на время."""
    match = _TIME_RE.match((raw or "").strip())
    if not match:
        return None
    hours, minutes = int(match.group(1)), int(match.group(2) or 0)
    if hours > 23 or minutes > 59:
        return None
    return f"{hours:02d}:{minutes:02d}"


def build_digest_time_view(fixer) -> tuple[str, object]:
    l10n = fixer.l10n
    digest = fixer.settings.digest
    tz = html.escape(digest.timezone or l10n("night_tz_server"))
    text = l10n("dg_time_view", time=digest.time, tz=tz)
    if not fixer.settings.modules.digest:
        text += "\n\n" + l10n("dg_time_module_off")
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text=l10n("btn_back"), callback_data="dg:back"))
    return text, builder.as_markup()


@router.callback_query(F.data == "dg:time")
async def cb_digest_time(query: CallbackQuery, state: FSMContext, fixer) -> None:
    await state.set_state(DigestTime.time)
    await state.update_data(since=time.time())
    await remember_panel(state, query.message)
    text, markup = build_digest_time_view(fixer)
    await safe_edit(query.message, text, markup)
    await query.answer()


@router.callback_query(F.data == "dg:back")
async def cb_digest_time_back(query: CallbackQuery, state: FSMContext, fixer) -> None:
    await state.clear()
    text, markup = build_toggles_menu(fixer)
    await safe_edit(query.message, text, markup)
    await query.answer()


@router.message(StateFilter(DigestTime.time), F.text)
async def on_digest_time(message: Message, state: FSMContext, fixer) -> None:
    l10n = fixer.l10n
    data = await state.get_data()
    # Reply на уведомление или давно забытое ожидание — это не время: отпускаем сообщение
    # дальше (ответ покупателю и т.п.), а ожидание снимаем.
    if message.reply_to_message is not None or time.time() - data.get("since", 0) > WAIT_SECONDS:
        await state.clear()
        raise SkipHandler()
    value = parse_time(message.text)
    if value is None:
        text, markup = build_digest_time_view(fixer)
        await show_in_panel(message, state, with_error(l10n("dg_time_bad"), text), markup)
        return
    fixer.settings.digest.time = value
    save_main_settings(fixer.settings)
    # Остаёмся на экране: видно, что сохранилось, можно сразу поправить ещё раз.
    await state.update_data(since=time.time())
    text, markup = build_digest_time_view(fixer)
    await show_in_panel(message, state, l10n("dg_time_saved", time=value) + "\n\n" + text, markup)
