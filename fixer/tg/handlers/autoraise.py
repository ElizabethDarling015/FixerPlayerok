"""Настройки → «🤖 Автоподнятие»: экран модуля, все настройки и выбор лотов — в одном сообщении.

У каждого лота есть и свой экран (кнопка «🤖 Автоподнятие» в карточке товара и «⚙️» в списке
лотов): там те же настройки, но только для этого лота. Первое же изменение копирует общие
настройки в `[autoraise.lots."<ID>"]`, дальше лот независим; «↩️ Вернуть общие» удаляет копию.

Значения вводятся сообщением: бот удаляет его и показывает результат (или «⚠️ …») в этом же
сообщении. Переключатели (вкл/выкл, режим, ночь, «проверок подряд») — нажатием.
Логика поднятия — `fixer/autoraise.py`.
"""
from __future__ import annotations

import asyncio
import datetime
import html
from contextlib import suppress

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from loguru import logger

from ...autoraise import (_is_active, _is_premium, current_interval, current_window, is_night,
                          target_position)
from ...settings import _check_hhmm, save_main_settings
from .common import nav_row, paginate, pager_row, remember_panel, safe_edit, show_in_panel, with_error

router = Router(name="autoraise")

SEPARATOR = "━━━━━━━━━━━━━━━━━━━"
LOTS_PER_PAGE = 10
NAME_LIMIT = 34
#: Название лота в кнопке «🛍 Лоты»: длиннее не нужно — Telegram сам обрезает по ширине кнопки.
BUTTON_NAME_LIMIT = 64

#: Поля ввода: ключ → (атрибут настроек, тип, мин, макс, множитель для хранения).
FIELDS = {
    "pos": ("position", "int", 1, 500, 1),
    "npos": ("night_position", "int", 1, 500, 1),
    "chk": ("check_interval", "min", 1, 1440, 60),
    "cd": ("cooldown", "min", 0, 10080, 60),
    "int": ("interval", "min", 5, 10080, 60),
    "nint": ("night_interval", "min", 5, 10080, 60),
    "dl": ("day_limit", "rub", 0, 1_000_000, 1),
    "nl": ("night_limit", "rub", 0, 1_000_000, 1),
    "res": ("min_balance_reserve", "rub", 0, 1_000_000, 1),
    "nf": ("night_from", "time", None, None, None),
    "nt": ("night_to", "time", None, None, None),
}

#: Последний загруженный список лотов (tg_user_id → [(id, name, premium, active)]).
_lots_cache: dict[int, list[tuple[str, str, bool, bool]]] = {}
#: Что известно о лоте с экрана «🤖 Автоподнятие лота» (item_id → (название, премиум, активен)).
_lot_info: dict[str, tuple[str, bool, bool]] = {}
#: Куда ведёт «Назад» с экрана лота (tg_user_id, item_id → callback): в карточку или в список лотов.
_lot_back: dict[tuple[int, str], str] = {}


class RaiseInput(StatesGroup):
    value = State()


def _kb(rows) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[r for r in rows if r])


def _btn(text: str, data: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=data)


def _minutes(seconds: float) -> str:
    minutes = int(round(seconds / 60))
    if minutes >= 60 and minutes % 60 == 0:
        return f"{minutes // 60} ч"
    return f"{minutes} мин"


def _rub(value: int) -> str:
    return f"{value:,} ₽".replace(",", " ")


def _limit(value: int, l10n) -> str:
    return _rub(value) if value else l10n("up_no_limit")


def _limit_line(value: int, l10n) -> str:
    """«Лимит 300 ₽» / «Без лимита» — для строк главного экрана."""
    return l10n("up_limit_value", limit=_rub(value)) if value else l10n("up_no_limit_cap")


def _short(name: str, limit: int = NAME_LIMIT) -> str:
    return name if len(name) <= limit else name[:limit - 1].rstrip() + "…"


def _time_label(l10n, params, night: bool) -> str:
    return l10n("up_night" if night else ("up_day" if params.night_enabled else "up_allday"))


def _param_lines(l10n, service, params, now: datetime.datetime, item_id: str | None = None) -> list[str]:
    """Строки с настройками — общими или одного лота (`item_id`): режим, проверка, ночь, траты, остаток."""
    state = service.state
    lines = []
    if params.mode == "position":
        lines.append(l10n("up_mode_position_line", position=target_position(params, now)))
        lines.append(l10n("up_check_line", check=_minutes(params.check_interval)))
        lines.append(l10n("up_cooldown_line", cooldown=_minutes(params.cooldown)))
        lines.append(l10n("up_streak_line", streak=params.streak))
    else:
        lines.append(l10n("up_mode_interval_line", interval=_minutes(current_interval(params, now))))
        nxt = service.next_interval_run(item_id)
        active = service.enabled and (item_id is None or item_id in service.cfg.items)
        if active and nxt:
            lines.append(l10n("up_next_run", time=nxt.strftime("%d.%m %H:%M")))
    if params.night_enabled:
        night_value = (l10n("up_night_pos", position=params.night_position) if params.mode == "position"
                       else l10n("up_night_int", interval=_minutes(params.night_interval)))
        lines.append(l10n("up_night_line", start=params.night_from, end=params.night_to, value=night_value,
                          limit=_limit_line(params.night_limit, l10n)))
    window = current_window(params, now)
    lines.append(l10n("up_spent_line", window=l10n("raise_window_" + window.kind),
                      spent=_rub(service.spent_in(window, item_id)), limit=_limit_line(window.limit, l10n)))
    if params.min_balance_reserve:
        lines.append(l10n("up_reserve_line", reserve=_rub(params.min_balance_reserve)))
    return lines


def _param_rows(l10n, params, suffix: str = "", prefix: str = "up") -> list[list]:
    """Кнопки настроек: у общего экрана `up:…`, у экрана лота `ul:…:<ID лота>` (`suffix`)."""
    def cb(*parts: str) -> str:
        return ":".join((prefix, *parts)) + suffix

    rows = [[_btn(l10n("up_btn_mode_position" if params.mode == "position" else "up_btn_mode_interval"),
                  cb("mode"))]]
    if params.mode == "position":
        rows.append([_btn(l10n("up_btn_chk", value=_minutes(params.check_interval)), cb("in", "chk")),
                     _btn(l10n("up_btn_pos", value=params.position), cb("in", "pos"))])
        rows.append([_btn(l10n("up_btn_cd", value=_minutes(params.cooldown)), cb("in", "cd")),
                     _btn(l10n("up_btn_streak", value=params.streak), cb("streak"))])
    else:
        rows.append([_btn(l10n("up_btn_int", value=_minutes(params.interval)), cb("in", "int"))])
    rows.append([_btn(l10n("up_btn_dl" if params.night_enabled else "up_btn_dl_all",
                           value=_limit(params.day_limit, l10n)), cb("in", "dl")),
                 _btn(l10n("up_btn_res", value=_rub(params.min_balance_reserve)), cb("in", "res"))])
    rows.append([_btn(l10n("up_btn_night_on" if params.night_enabled else "up_btn_night_off"), cb("night"))])
    if params.night_enabled:
        rows.append([_btn(l10n("up_btn_nf", value=params.night_from), cb("in", "nf")),
                     _btn(l10n("up_btn_nt", value=params.night_to), cb("in", "nt"))])
        night_btn = (_btn(l10n("up_btn_npos", value=params.night_position), cb("in", "npos"))
                     if params.mode == "position"
                     else _btn(l10n("up_btn_nint", value=_minutes(params.night_interval)), cb("in", "nint")))
        rows.append([night_btn, _btn(l10n("up_btn_nl", value=_limit(params.night_limit, l10n)), cb("in", "nl"))])
    return rows


def build_screen(fixer, now: datetime.datetime | None = None) -> tuple[str, InlineKeyboardMarkup]:
    l10n = fixer.l10n
    service = fixer.autoraise
    cfg = fixer.settings.autoraise
    now = now or service.now()
    night = is_night(cfg, now)
    state = service.state
    enabled = service.enabled

    lines = [l10n("up_title", status=l10n("up_on" if enabled else "up_off"),
                  time=_time_label(l10n, cfg, night))]
    lines.extend(_param_lines(l10n, service, cfg, now))

    lines.append(SEPARATOR)
    if not cfg.items:
        lines.append(l10n("up_no_items"))
    else:
        if any(service.params(i).mode == "position" for i in cfg.items):
            checked = max(state.get("last_check") or 0, state.get("refreshed_at") or 0)
            head = l10n("up_positions_head")
            if checked:
                head += " " + l10n("up_checked_at", time=service.local(checked).strftime("%H:%M"))
            lines.append(head)
        else:
            lines.append(l10n("up_items_head"))
        for item_id in cfg.items:
            params = service.params(item_id)
            entry = state["positions"].get(item_id, {})
            name = html.escape(_short(entry.get("name") or state["names"].get(item_id) or item_id[:8]))
            own = " 🛠" if service.has_own(item_id) else ""
            lines.append("• " + name + own + " — " + _item_status(l10n, params, entry, target_position(params, now)))
    lines.append(SEPARATOR)
    lines.append(l10n("up_hint"))

    rows = [[_btn(l10n("up_btn_on" if enabled else "up_btn_off"), "up:on")]]
    # «Режим» стоит в одном ряду с переключателем модуля, как раньше.
    param_rows = _param_rows(l10n, cfg)
    rows[0].append(param_rows[0][0])
    rows.extend(param_rows[1:])
    rows.append([_btn(l10n("up_btn_lots", count=len(cfg.items)), "up:l:0"), _btn(l10n("ld_btn_refresh"), "up:r")])
    rows.append(nav_row(l10n))
    return "\n".join(lines), _kb(rows)


# ----------------------------------------------------------------------
# Экран автоподнятия одного лота
# ----------------------------------------------------------------------

def build_lot_screen(fixer, item_id: str, back: str | None = None,
                     now: datetime.datetime | None = None) -> tuple[str, InlineKeyboardMarkup]:
    """Настройки автоподнятия лота: свои, а пока их нет — общие (первое изменение их копирует)."""
    l10n = fixer.l10n
    service = fixer.autoraise
    cfg = service.cfg
    params = service.params(item_id)
    now = now or service.now()
    marked = item_id in cfg.items
    info = _lot_info.get(item_id)
    entry = service.state["positions"].get(item_id, {})
    name = (info[0] if info else None) or entry.get("name") or service.state["names"].get(item_id) or item_id[:8]

    lines = [l10n("ul_title", status=l10n("up_on" if marked else "up_off"),
                  time=_time_label(l10n, params, is_night(params, now))),
             l10n("ul_name", name=html.escape(_short(name))),
             l10n("ul_settings_own" if service.has_own(item_id) else "ul_settings_shared")]
    if marked and not service.enabled:
        lines.append(l10n("ul_module_off"))
    if info and not (info[1] and info[2]):
        lines.append(l10n("ul_not_premium"))
    lines.append(SEPARATOR)
    lines.extend(_param_lines(l10n, service, params, now, item_id))
    if marked:
        lines.append(l10n("ul_now_line", status=_item_status(l10n, params, entry, target_position(params, now))))
    lines.append(SEPARATOR)
    lines.append(l10n("ul_hint"))

    suffix = f":{item_id}"
    param_rows = _param_rows(l10n, params, suffix=suffix, prefix="ul")
    rows = [[_btn(l10n("ul_btn_on" if marked else "ul_btn_off"), f"ul:on{suffix}")], *param_rows]
    if service.has_own(item_id):
        rows.append([_btn(l10n("ul_btn_drop"), f"ul:drop{suffix}")])
    rows.append(nav_row(l10n, back or f"it:v:{item_id}"))
    return "\n".join(lines), _kb(rows)


def _item_status(l10n, cfg, entry: dict, target: int) -> str:
    note = entry.get("note")
    if note in ("not_premium", "not_active", "not_found", "error"):
        return l10n("up_item_" + note)
    if cfg.mode != "position":
        return l10n("up_item_waiting")
    pos = entry.get("pos")
    if pos is None:
        return l10n("up_item_unchecked")
    if pos <= target:
        return l10n("up_item_ok", pos=pos)
    return l10n("up_item_low", pos=pos, streak=entry.get("streak", 0), need=cfg.streak)


def build_lots_screen(l10n, lots: list[tuple[str, str, bool, bool]], marked: list[str], page: int,
                      names: dict | None = None, own=()) -> tuple[str, InlineKeyboardMarkup]:
    """`own` — ID лотов со своими настройками автоподнятия (у них «🛠» вместо «⚙️»)."""
    names = names or {}
    premium = [lot for lot in lots if lot[2] and lot[3]]
    others = len([lot for lot in lots if lot[3] and not lot[2]])
    known = {lot[0] for lot in premium}
    # Отмеченные, которых нет среди активных премиум-лотов, — тоже в списке (чтобы снять отметку).
    lost = [(item_id, names.get(item_id) or item_id[:8], False, False) for item_id in marked if item_id not in known]
    rows_src = premium + lost
    chunk, page, pages, _ = paginate(rows_src, page, LOTS_PER_PAGE)
    text = [l10n("up_lots_title"), SEPARATOR, l10n("up_lots_hint")]
    if not rows_src:
        text.append(l10n("up_lots_empty"))
    if others:
        text.append(l10n("up_lots_regular", count=others))
    rows = []
    for item_id, name, is_premium, _active in chunk:
        on = item_id in marked
        mark = "✅" if on else "▫️"
        warn = "" if is_premium else " ⚠️"
        rows.append([_btn(f"{mark} {_short(name, BUTTON_NAME_LIMIT)}{warn}", f"up:t:{item_id}"),
                     _btn("🛠" if item_id in own else "⚙️", f"ul:w:{page}:{item_id}")])
    pager = pager_row("up:l", page, pages)
    if pager:
        rows.append(pager)
    rows.append([_btn(l10n("btn_back"), "up"), *nav_row(l10n)])
    return "\n".join(text), _kb(rows)


def _input_screen(l10n, key: str, fixer, item_id: str | None = None) -> tuple[str, InlineKeyboardMarkup]:
    service = fixer.autoraise
    cfg = service.params(item_id) if item_id else fixer.settings.autoraise
    attr, kind, lo, hi, mult = FIELDS[key]
    current = getattr(cfg, attr)
    if kind == "min":
        shown = _minutes(current)
    elif kind == "rub":
        shown = _limit(current, l10n) if attr != "min_balance_reserve" else _rub(current)
    else:
        shown = str(current)
    if item_id:
        name = service.state["names"].get(item_id) or (_lot_info.get(item_id) or ("",))[0] or item_id[:8]
        head = l10n("ul_input_head", name=html.escape(_short(name)))
        cancel = f"ul:s:{item_id}"
    else:
        head, cancel = l10n("up_title_short"), "up:cancel"
    text = (head + "\n" + SEPARATOR + "\n"
            + l10n("up_in_" + key, current=html.escape(shown), lo=lo, hi=hi))
    return text, _kb([[_btn(l10n("wd_btn_cancel"), cancel)]])


def parse_value(key: str, raw: str) -> tuple[object | None, str | None]:
    """Значение для поля или (None, ключ ошибки)."""
    attr, kind, lo, hi, mult = FIELDS[key]
    raw = (raw or "").strip().replace(" ", "").replace("₽", "")
    if kind == "time":
        try:
            return _check_hhmm(raw.replace(".", ":")), None
        except ValueError:
            return None, "up_err_time"
    if not raw.isdigit():
        return None, "up_err_number"
    value = int(raw)
    if not lo <= value <= hi:
        return None, "up_err_range"
    return value * mult, None


async def _answer(query: CallbackQuery, text: str | None = None, alert: bool = False) -> None:
    with suppress(Exception):
        await query.answer(text, show_alert=alert)


async def _show(query: CallbackQuery, fixer) -> None:
    text, markup = build_screen(fixer)
    await safe_edit(query.message, text, markup)


def _save(fixer) -> None:
    save_main_settings(fixer.settings)


@router.callback_query(F.data == "up")
async def cb_screen(query: CallbackQuery, fixer, state: FSMContext) -> None:
    await state.clear()
    await _answer(query)
    await _show(query, fixer)


@router.callback_query(F.data == "up:r")
async def cb_refresh(query: CallbackQuery, fixer, state: FSMContext) -> None:
    """«🔄 Обновить»: места лотов запрашиваются у Playerok сейчас (без поднятий)."""
    await state.clear()
    service = fixer.autoraise
    if fixer.account is None or not getattr(fixer, "playerok_connected", False):
        await _answer(query, fixer.l10n("up_offline"), alert=True)
        return
    if service.cfg.items and not service._busy:
        await _answer(query, fixer.l10n("up_refreshing"))
        service._busy = True
        try:
            await service.refresh_positions()
        except Exception:
            logger.exception("[autoraise] Не удалось обновить места")
        finally:
            service._busy = False
    else:
        await _answer(query)
    await _show(query, fixer)


@router.callback_query(F.data == "up:cancel")
async def cb_cancel(query: CallbackQuery, fixer, state: FSMContext) -> None:
    await cb_screen(query, fixer, state)


@router.callback_query(F.data == "up:on")
async def cb_toggle(query: CallbackQuery, fixer) -> None:
    modules = fixer.settings.modules
    modules.autoraise = not modules.autoraise
    _save(fixer)
    if modules.autoraise:
        fixer.autoraise.restart_clocks()
    logger.info("[autoraise] Автоподнятие {}", "включено" if modules.autoraise else "выключено")
    await _answer(query)
    await _show(query, fixer)


@router.callback_query(F.data == "up:mode")
async def cb_mode(query: CallbackQuery, fixer) -> None:
    cfg = fixer.settings.autoraise
    cfg.mode = "interval" if cfg.mode == "position" else "position"
    _save(fixer)
    if cfg.mode == "interval":
        fixer.autoraise.reset_interval_clock()
    else:
        fixer.autoraise.force_check()  # проверить места сразу
    await _answer(query)
    await _show(query, fixer)


@router.callback_query(F.data == "up:night")
async def cb_night(query: CallbackQuery, fixer) -> None:
    cfg = fixer.settings.autoraise
    cfg.night_enabled = not cfg.night_enabled
    _save(fixer)
    await _answer(query)
    await _show(query, fixer)


@router.callback_query(F.data == "up:streak")
async def cb_streak(query: CallbackQuery, fixer) -> None:
    cfg = fixer.settings.autoraise
    cfg.streak = cfg.streak % 3 + 1
    _save(fixer)
    await _answer(query)
    await _show(query, fixer)


@router.callback_query(F.data.startswith("up:in:"))
async def cb_input(query: CallbackQuery, fixer, state: FSMContext) -> None:
    key = query.data.split(":", 2)[2]
    if key not in FIELDS:
        await _answer(query)
        return
    await state.set_state(RaiseInput.value)
    await state.update_data(field=key, item_id=None)
    await remember_panel(state, query.message)
    await _answer(query)
    text, markup = _input_screen(fixer.l10n, key, fixer)
    await safe_edit(query.message, text, markup)


@router.message(StateFilter(RaiseInput.value))
async def on_input(message: Message, state: FSMContext, fixer) -> None:
    l10n = fixer.l10n
    data = await state.get_data()
    key = data.get("field")
    item_id = data.get("item_id")  # есть — вводим значение для лота, нет — общее
    if key not in FIELDS:
        await state.clear()
        return
    value, error = parse_value(key, message.text or "")
    if error:
        attr, _, lo, hi, _ = FIELDS[key]
        text, markup = _input_screen(l10n, key, fixer, item_id)
        await show_in_panel(message, state, with_error(l10n(error, lo=lo, hi=hi), text), markup)
        return
    attr = FIELDS[key][0]
    service = fixer.autoraise
    # Первое изменение у лота копирует в него общие настройки; дальше лот независим.
    target = service.cfg.ensure_lot(item_id) if item_id else service.cfg
    setattr(target, attr, value)
    _save(fixer)
    if key in ("int", "nint"):
        service.reset_interval_clock(item_id)
    if key in ("pos", "npos", "chk"):
        service.force_check(item_id)  # новое значение — проверим места сразу
    logger.info("[autoraise] {}{} = {}", f"лот {item_id}: " if item_id else "", attr, value)
    if item_id:
        text, markup = build_lot_screen(fixer, item_id, _lot_back.get((message.from_user.id, item_id)))
    else:
        text, markup = build_screen(fixer)
    await show_in_panel(message, state, text, markup)
    await state.clear()


async def _load_lots(fixer) -> list[tuple[str, str, bool, bool]]:
    # Как «🛍 Товары»: постранично по 24 (страница больше — Playerok отвечает 403).
    from ...storefront import ACTIVE_STATUSES, fetch_items
    items = await asyncio.to_thread(fetch_items, fixer.account, ACTIVE_STATUSES)
    lots = []
    for it in items:
        if getattr(it, "id", None):
            lots.append((it.id, it.name or it.id, _is_premium(it), _is_active(it)))
    return lots


@router.callback_query(F.data.regexp(r"^up:l:\d+$"))
async def cb_lots(query: CallbackQuery, fixer) -> None:
    l10n = fixer.l10n
    if fixer.account is None or not getattr(fixer, "playerok_connected", False):
        await _answer(query, l10n("up_offline"), alert=True)
        return
    await _answer(query)
    page = int(query.data.rsplit(":", 1)[1])
    try:
        lots = await _load_lots(fixer)
    except Exception as exc:
        logger.warning("[autoraise] Список лотов не загрузился: {}", exc)
        await _answer(query, l10n("up_lots_failed", error=str(exc)[:150]), alert=True)
        return
    _lots_cache[query.from_user.id] = lots
    text, markup = build_lots_screen(l10n, lots, fixer.settings.autoraise.items, page,
                                     fixer.autoraise.state["names"], own=fixer.settings.autoraise.lots)
    await safe_edit(query.message, text, markup)


@router.callback_query(F.data.startswith("up:t:"))
async def cb_toggle_lot(query: CallbackQuery, fixer) -> None:
    item_id = query.data.split(":", 2)[2]
    lots = _lots_cache.get(query.from_user.id) or []
    lot = next((lot for lot in lots if lot[0] == item_id), None)
    cfg = fixer.settings.autoraise
    on = item_id not in cfg.items
    if on and (lot is None or not (lot[2] and lot[3])):
        await _answer(query, fixer.l10n("up_lot_not_premium"), alert=True)
        return
    fixer.autoraise.set_marked(item_id, lot[1] if lot else None, on)
    if on:
        fixer.autoraise.force_check(item_id)
    _save(fixer)
    await _answer(query)
    # Остаёмся на той же странице списка.
    marked_page = 0
    premium = [x for x in lots if x[2] and x[3]]
    ids = [x[0] for x in premium]
    if item_id in ids:
        marked_page = ids.index(item_id) // LOTS_PER_PAGE
    text, markup = build_lots_screen(fixer.l10n, lots, cfg.items, marked_page, fixer.autoraise.state["names"],
                                     own=cfg.lots)
    await safe_edit(query.message, text, markup)


# ----------------------------------------------------------------------
# Обработчики экрана лота (callback_data: ul:<действие>:…:<ID лота>)
# ----------------------------------------------------------------------

async def _fetch_lot_info(fixer, item_id: str) -> None:
    """Название лота, премиум ли он и в продаже ли — с Playerok (один запрос)."""
    if fixer.account is None or not getattr(fixer, "playerok_connected", False):
        return
    try:
        item = await fixer.autoraise._get_item(item_id)
    except Exception as exc:
        logger.warning("[autoraise] Лот {} не загрузился: {}", item_id, exc)
        return
    if item is None:
        _lot_info.pop(item_id, None)
        return
    _lot_info[item_id] = (item.name or item_id, _is_premium(item), _is_active(item))
    if item.name:
        fixer.autoraise.state["names"][item_id] = item.name


async def _show_lot(query: CallbackQuery, fixer, item_id: str) -> None:
    back = _lot_back.get((query.from_user.id, item_id))
    text, markup = build_lot_screen(fixer, item_id, back)
    await safe_edit(query.message, text, markup)


@router.callback_query(F.data.startswith("ul:v:") | F.data.startswith("ul:w:") | F.data.startswith("ul:s:"))
async def cb_lot_open(query: CallbackQuery, fixer, state: FSMContext) -> None:
    """`ul:v:<ID>` — из карточки товара, `ul:w:<стр>:<ID>` — из списка лотов, `ul:s:<ID>` — показать
    снова (отмена ввода): «Назад» при этом не меняется и лот заново не запрашивается."""
    await state.clear()
    parts = query.data.split(":")
    action = parts[1]
    uid = query.from_user.id
    if action == "w":
        item_id = ":".join(parts[3:])
        _lot_back[(uid, item_id)] = f"up:l:{parts[2]}"
    else:
        item_id = ":".join(parts[2:])
        if action == "v":
            _lot_back[(uid, item_id)] = f"it:v:{item_id}"
    await _answer(query)
    if action != "s":
        await _fetch_lot_info(fixer, item_id)
    await _show_lot(query, fixer, item_id)


@router.callback_query(F.data.startswith("ul:on:"))
async def cb_lot_toggle(query: CallbackQuery, fixer) -> None:
    """Включить / выключить автоподнятие этого лота (отметка, как «✅» в списке лотов)."""
    item_id = query.data.split(":", 2)[2]
    service = fixer.autoraise
    if item_id in service.cfg.items:
        service.set_marked(item_id, None, False)
    else:
        if item_id not in _lot_info:
            await _fetch_lot_info(fixer, item_id)
        info = _lot_info.get(item_id)
        if info is None:
            await _answer(query, fixer.l10n("ul_lot_gone"), alert=True)
            return
        if not (info[1] and info[2]):
            await _answer(query, fixer.l10n("up_lot_not_premium"), alert=True)
            await _show_lot(query, fixer, item_id)
            return
        service.set_marked(item_id, info[0], True)
        service.force_check(item_id)
    _save(fixer)
    await _answer(query)
    await _show_lot(query, fixer, item_id)


@router.callback_query(F.data.startswith("ul:mode:"))
async def cb_lot_mode(query: CallbackQuery, fixer) -> None:
    item_id = query.data.split(":", 2)[2]
    service = fixer.autoraise
    lot = service.cfg.ensure_lot(item_id)
    lot.mode = "interval" if lot.mode == "position" else "position"
    _save(fixer)
    if lot.mode == "interval":
        service.reset_interval_clock(item_id)
    else:
        service.force_check(item_id)
    await _answer(query)
    await _show_lot(query, fixer, item_id)


@router.callback_query(F.data.startswith("ul:night:"))
async def cb_lot_night(query: CallbackQuery, fixer) -> None:
    item_id = query.data.split(":", 2)[2]
    lot = fixer.autoraise.cfg.ensure_lot(item_id)
    lot.night_enabled = not lot.night_enabled
    _save(fixer)
    await _answer(query)
    await _show_lot(query, fixer, item_id)


@router.callback_query(F.data.startswith("ul:streak:"))
async def cb_lot_streak(query: CallbackQuery, fixer) -> None:
    item_id = query.data.split(":", 2)[2]
    lot = fixer.autoraise.cfg.ensure_lot(item_id)
    lot.streak = lot.streak % 3 + 1
    _save(fixer)
    await _answer(query)
    await _show_lot(query, fixer, item_id)


@router.callback_query(F.data.startswith("ul:drop:"))
async def cb_lot_drop(query: CallbackQuery, fixer) -> None:
    """«↩️ Вернуть общие настройки»: собственные настройки лота удаляются."""
    item_id = query.data.split(":", 2)[2]
    service = fixer.autoraise
    service.cfg.drop_lot(item_id)
    _save(fixer)
    service.force_check(item_id)
    service.state["positions"].get(item_id, {}).pop("interval_at", None)
    service.save()
    await _answer(query, fixer.l10n("ul_dropped"))
    await _show_lot(query, fixer, item_id)


@router.callback_query(F.data.startswith("ul:in:"))
async def cb_lot_input(query: CallbackQuery, fixer, state: FSMContext) -> None:
    _, _, key, item_id = query.data.split(":", 3)
    if key not in FIELDS:
        await _answer(query)
        return
    await state.set_state(RaiseInput.value)
    await state.update_data(field=key, item_id=item_id)
    await remember_panel(state, query.message)
    await _answer(query)
    text, markup = _input_screen(fixer.l10n, key, fixer, item_id)
    await safe_edit(query.message, text, markup)


__all__ = ["router", "build_screen", "build_lot_screen", "build_lots_screen", "parse_value"]
