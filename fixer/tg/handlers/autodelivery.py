"""Раздел «📦 Автовыдача»: склады, их позиции и лоты, привязанные к складам.

* **Склад** — файл с позициями товара. Обычный: каждая продажа забирает следующую позицию.
  Бесконечный (♾): одна позиция выдаётся каждому покупателю и не убывает.
* **Лот** привязывается к складу только из карточки «🛍 Товаров» (кнопка «📦 Автовыдача»):
  бот запоминает ID лота, дату создания и картинку — по ним узнаёт продажу, даже если
  название лота поменяли (см. autodelivery_binding.py). Несколько лотов (креативов) могут
  брать товар из одного склада.
* **Основной и доп. склады лота.** Первый привязанный склад — основной: с него идёт автовыдача.
  Следующий склад, привязанный к тому же лоту, — дополнительный (их может быть несколько):
  с него товар выдаётся только вручную, кнопкой «📦 Выдать доп.» под «Новой сделкой» и в
  карточке «⏳ Сделок в работе», каждый раз через подтверждение.

Весь ввод (название склада, позиции, номер удаляемой позиции) идёт в одном сообщении бота:
ваше сообщение удаляется, результат или ошибка «⚠️ …» — в том же сообщении.

Склады в callback-данных адресуются индексом в отсортированном списке (название может быть
длиннее лимита callback_data в 64 байта), лоты — ID лота на Playerok.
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
from aiogram.utils.keyboard import InlineKeyboardBuilder
from loguru import logger

from ... import stocks
from ...autodelivery_binding import binding_from_item, match_item
from ...settings import AutoDeliveryStock
from .common import nav_row, on_off, pager_row, paginate, remember_panel, safe_edit, show_in_panel, with_error

router = Router(name="autodelivery")

#: Позиций склада на страницу просмотра.
VIEW_PAGE = 10
#: Длина позиции при показе (длинные обрезаются «…»).
VALUE_LIMIT = 200
NAME_LIMIT = 60
BUTTON_LIMIT = 40
#: Сколько ждать ввод; потом сообщения снова обычные.
WAIT_SECONDS = 10 * 60
SEPARATOR = "━━━━━━━━━━━━━━━━━━━"
ACTIVE_STATUS_NAMES = ("APPROVED", "PENDING_MODERATION", "PENDING_APPROVAL")


class AdInput(StatesGroup):
    name = State()      # название нового склада
    items = State()     # позиции для пополнения (или позиция бесконечного склада)
    delete = State()    # номер удаляемой позиции


# ----------------------------------------------------------------------
# Помощники
# ----------------------------------------------------------------------

def stock_names(fixer) -> list[str]:
    """Склады в порядке создания (как в autodelivery.toml): «Склад 1», «Склад 2»…"""
    return list(fixer.autodelivery_config.stocks)


def stock_label(fixer, name: str) -> str:
    """«Склад 1 (ЧатГПТ)» — номер по порядку создания и название склада."""
    return fixer.l10n("ad_stock_label", number=stock_index(fixer, name) + 1, name=name)


def stock_by_index(fixer, index: int) -> str | None:
    names = stock_names(fixer)
    return names[index] if 0 <= index < len(names) else None


def stock_index(fixer, name: str) -> int:
    names = stock_names(fixer)
    return names.index(name) if name in names else 0


def _short(value: str, limit: int) -> str:
    value = value.strip()
    return value if len(value) <= limit else value[:limit - 1] + "…"


def binding_for(fixer, item) -> tuple[str, object] | None:
    """Привязка лота витрины: по ID, иначе по дате создания или (у старых записей) названию."""
    config = fixer.autodelivery_config
    found = config.lot_by_item_id(getattr(item, "id", None))
    if found is not None:
        return found
    match = match_item(config, item)
    if match is not None and match.exact:
        return match.key, match.lot
    return None


def _status(item) -> str | None:
    status = getattr(item, "status", None)
    return getattr(status, "name", None) or (str(status) if status else None)


def _active_ids() -> set[str] | None:
    """ID активных лотов из кэша «🛍 Товаров» (None — список ещё не загружался)."""
    from .items import cache
    items = cache.peek()
    return {getattr(it, "id", None) for it in items} if items else None


async def _answer(query: CallbackQuery, text: str | None = None, alert: bool = False) -> None:
    with suppress(Exception):
        await query.answer(text, show_alert=alert)


def _int_part(data: str, position: int) -> int:
    try:
        return int(data.split(":")[position])
    except (IndexError, ValueError):
        return -1


# ----------------------------------------------------------------------
# Экраны складов
# ----------------------------------------------------------------------

def build_stocks_list(fixer) -> tuple[str, object]:
    l10n = fixer.l10n
    config = fixer.autodelivery_config
    lines = [l10n("ad_title")]
    if not fixer.settings.modules.autodelivery:
        lines.append(l10n("ad_module_off"))
    lines.append(SEPARATOR)
    names = stock_names(fixer)
    if names:
        for name in names:
            lines.append(l10n("ad_stock_line", label=html.escape(stock_label(fixer, name)),
                              left=stocks.left_text(fixer, name)))
            lots = config.lots_of(name)
            for key, lot in lots:
                lines.append(l10n("ad_stock_line_lot", name=html.escape(lot.name or key)))
            extra = config.extra_lots_of(name)
            for key, lot in extra:
                lines.append(l10n("ad_stock_line_extra_lot", name=html.escape(lot.name or key)))
            if not lots and not extra:
                lines.append(l10n("ad_stock_line_no_lots"))
            lines.append("")
        lines.append(l10n("ad_hint"))
    else:
        lines.append(l10n("ad_no_stocks"))

    builder = InlineKeyboardBuilder()
    for index, name in enumerate(names):
        builder.row(InlineKeyboardButton(text=_short(stock_label(fixer, name), BUTTON_LIMIT),
                                         callback_data=f"ad:s:{index}"))
    builder.row(InlineKeyboardButton(text=l10n("ad_btn_new_stock"), callback_data="ad:new"))
    builder.row(*nav_row(l10n))
    return "\n".join(lines), builder.as_markup()


def build_stock_view(fixer, name: str, notice: str | None = None) -> tuple[str, object]:
    l10n = fixer.l10n
    config = fixer.autodelivery_config
    conf = config.stocks[name]
    index = stock_index(fixer, name)
    text = l10n("ad_stock_title", name=html.escape(stock_label(fixer, name)),
                kind=l10n("ad_kind_infinite") if conf.infinite else l10n("ad_kind_normal"),
                left=stocks.left_text(fixer, name), deactivate=on_off(l10n, conf.deactivate_when_empty))
    count = stocks.size(fixer, name)
    if conf.infinite and count > 1:
        text += "\n" + l10n("ad_infinite_many", count=count)

    lots = config.lots_of(name)
    active = _active_ids()
    text += "\n" + SEPARATOR + "\n"
    if lots:
        lines = [l10n("ad_stock_lots", count=len(lots))]
        for key, lot in lots:
            item_id = lot.item_id or ""
            mark = "⏸ " if active is not None and item_id and item_id not in active else ""
            lines.append(l10n("ad_lot_line", mark=mark, name=html.escape(lot.name or key)))
        text += "\n".join(lines)
    else:
        text += l10n("ad_stock_no_lots")
    extra_lots = config.extra_lots_of(name)
    if extra_lots:
        lines = [l10n("ad_stock_extra_lots", count=len(extra_lots))]
        for key, lot in extra_lots:
            lines.append(l10n("ad_lot_line", mark="", name=html.escape(lot.name or key)))
        text += "\n\n" + "\n".join(lines)
    if notice:
        text = notice + "\n\n" + text

    builder = InlineKeyboardBuilder()
    fill_key = "ad_btn_set_item" if conf.infinite else "ad_btn_refill"
    builder.row(InlineKeyboardButton(text=l10n("ad_btn_view"), callback_data=f"ad:v:{index}:0"),
                InlineKeyboardButton(text=l10n(fill_key), callback_data=f"ad:add:{index}"))
    builder.row(InlineKeyboardButton(text=l10n("ad_btn_infinite", state=on_off(l10n, conf.infinite)),
                                     callback_data=f"ad:inf:{index}"),
                InlineKeyboardButton(text=l10n("ad_btn_deactivate", state=on_off(l10n, conf.deactivate_when_empty)),
                                     callback_data=f"ad:dea:{index}"))
    for lot_index, (key, lot) in enumerate(lots[:20]):
        label = "🎁 " + _short(lot.name or key, BUTTON_LIMIT)
        callback = f"adl:{lot.item_id}:{index}" if lot.item_id else f"adu:{index}:{lot_index}"
        builder.row(InlineKeyboardButton(text=label, callback_data=callback))
    for key, lot in extra_lots[:20]:
        if lot.item_id:
            builder.row(InlineKeyboardButton(text="➕ " + _short(lot.name or key, BUTTON_LIMIT),
                                             callback_data=f"adl:{lot.item_id}:{index}"))
    builder.row(InlineKeyboardButton(text=l10n("ad_btn_add_lot"), callback_data=f"ad:al:{index}:0"),
                InlineKeyboardButton(text=l10n("ad_btn_delete_stock"), callback_data=f"ad:del:{index}"))
    builder.row(*nav_row(l10n, "ad"))
    return text, builder.as_markup()


#: Лотов на странице «➕ Добавить лот».
ADD_LOT_PER_PAGE = 8


def build_add_lot(fixer, name: str, items: list, page: int) -> tuple[str, object]:
    """«➕ Добавить лот»: ваши лоты с Playerok — нажатый лот начинает выдаваться с этого склада."""
    from .items import item_button_text

    l10n = fixer.l10n
    index = stock_index(fixer, name)
    text = l10n("ad_add_lot_title", stock=html.escape(stock_label(fixer, name)))
    if not items:
        text += "\n\n" + l10n("ad_add_lot_empty")
    pages = max(1, (len(items) + ADD_LOT_PER_PAGE - 1) // ADD_LOT_PER_PAGE)
    page = min(max(page, 0), pages - 1)
    builder = InlineKeyboardBuilder()
    for item in items[page * ADD_LOT_PER_PAGE:(page + 1) * ADD_LOT_PER_PAGE]:
        found = binding_for(fixer, item)
        if found is None:
            mark = ""
        elif found[1].stock == name:
            mark = "✅ "
        elif name in found[1].extra_stocks:
            mark = "➕ "
        else:
            mark = f"📦{stock_index(fixer, found[1].stock) + 1} "
        builder.row(InlineKeyboardButton(text=_short(mark + item_button_text(item), BUTTON_LIMIT),
                                         callback_data=f"ad:alp:{index}:{item.id}"))
    if pages > 1:
        builder.row(*pager_row(f"ad:al:{index}", page, pages))
    builder.row(*nav_row(l10n, f"ad:s:{index}"))
    return text, builder.as_markup()


def build_items_view(fixer, name: str, page: int, *, deleting: bool = False,
                     notice: str | None = None) -> tuple[str, object, list[str], int]:
    """Позиции склада по страницам. Возвращает (текст, кнопки, все позиции, страница)."""
    l10n = fixer.l10n
    index = stock_index(fixer, name)
    items = stocks.read_items(fixer, name)
    page_items, page, total_pages, start = paginate(items, page, VIEW_PAGE)
    lines = [l10n("ad_view_title", name=html.escape(stock_label(fixer, name)), total=len(items))]
    if page_items:
        for number, value in enumerate(page_items, start + 1):
            lines.append(f"{number}. <code>{html.escape(_short(value, VALUE_LIMIT))}</code>")
    else:
        lines.append(l10n("ad_view_empty"))
    text = "\n".join(lines)
    if deleting:
        text = l10n("ad_delete_prompt") + "\n\n" + text
    if notice:
        text = notice + "\n\n" + text

    builder = InlineKeyboardBuilder()
    prefix = f"ad:rm:{index}" if deleting else f"ad:v:{index}"
    if pager := pager_row(prefix, page, total_pages):
        builder.row(*pager)
    if deleting:
        builder.row(InlineKeyboardButton(text=l10n("ad_btn_done"), callback_data=f"ad:v:{index}:{page}"))
    else:
        if items:
            builder.row(InlineKeyboardButton(text=l10n("ad_btn_delete_items"), callback_data=f"ad:rm:{index}:{page}"))
        builder.row(*nav_row(l10n, f"ad:s:{index}"))
    return text, builder.as_markup(), items, page


def _back_markup(l10n, callback: str, extra: list[InlineKeyboardButton] | None = None):
    rows = [extra] if extra else []
    rows.append([InlineKeyboardButton(text=l10n("btn_cancel"), callback_data=callback)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ----------------------------------------------------------------------
# Экран лота
# ----------------------------------------------------------------------

def build_lot_view(fixer, item, origin: int | None = None, notice: str | None = None) -> tuple[str, object]:
    from .items import _status_label, comment_field

    l10n = fixer.l10n
    found = binding_for(fixer, item)
    text = l10n("ad_lot_title", name=html.escape(getattr(item, "name", None) or "?"))
    extras: list[str] = []
    if found is not None:
        stock = found[1].stock
        extras = [name for name in found[1].extra_stocks if name in fixer.autodelivery_config.stocks]
        text += "\n" + l10n("ad_lot_on", stock=html.escape(stock_label(fixer, stock)),
                             left=stocks.left_text(fixer, stock))
        if extras:
            text += "\n" + l10n("ad_lot_extras")
            for name in extras:
                text += "\n" + l10n("ad_lot_extra_line", stock=html.escape(stock_label(fixer, name)),
                                     left=stocks.left_text(fixer, name))
    else:
        text += "\n" + l10n("ad_lot_off")
    warnings = []
    if not fixer.settings.modules.autodelivery:
        warnings.append(l10n("ad_warn_module"))
    status = _status(item)
    if status and status not in ACTIVE_STATUS_NAMES:
        warnings.append(l10n("ad_warn_status", status=_status_label(l10n, status)))
    if comment_field(item)[1].strip():
        warnings.append(l10n("ad_warn_comment"))
    if warnings:
        text += "\n" + SEPARATOR + "\n" + "\n".join(warnings)
    if notice:
        text = notice + "\n\n" + text

    suffix = f":{origin}" if origin is not None and origin >= 0 else ""
    builder = InlineKeyboardBuilder()
    if found is not None:
        stock = found[1].stock
        builder.row(InlineKeyboardButton(text=l10n("ad_btn_open_stock",
                                                   stock=_short(stock_label(fixer, stock), BUTTON_LIMIT)),
                                         callback_data=f"ad:s:{stock_index(fixer, stock)}"))
        for name in extras:
            index = stock_index(fixer, name)
            builder.row(InlineKeyboardButton(text=l10n("ad_btn_open_extra",
                                                       stock=_short(stock_label(fixer, name), BUTTON_LIMIT)),
                                             callback_data=f"ad:s:{index}"),
                        InlineKeyboardButton(text=l10n("ad_btn_remove_extra"),
                                             callback_data=f"adlxr:{item.id}:{index}{suffix}"))
        builder.row(InlineKeyboardButton(text=l10n("ad_btn_add_extra"), callback_data=f"adlx:{item.id}{suffix}"))
        builder.row(InlineKeyboardButton(text=l10n("ad_btn_change_stock"), callback_data=f"adlon:{item.id}{suffix}"),
                    InlineKeyboardButton(text=l10n("ad_btn_disable"), callback_data=f"adloff:{item.id}{suffix}"))
    else:
        builder.row(InlineKeyboardButton(text=l10n("ad_btn_enable"), callback_data=f"adlon:{item.id}{suffix}"))
    back = f"ad:s:{origin}" if suffix else f"it:v:{item.id}"
    builder.row(*nav_row(l10n, back))
    return text, builder.as_markup()


def build_choose_stock(fixer, item, origin: int | None = None, error: str | None = None,
                       extra: bool = False) -> tuple[str, object]:
    """Выбор склада для лота: основного (`extra=False`) или дополнительного."""
    l10n = fixer.l10n
    prompt = l10n("ad_choose_extra") if extra else l10n("ad_choose_stock")
    text = l10n("ad_lot_title", name=html.escape(getattr(item, "name", None) or "?")) + "\n\n" + prompt
    if error:
        text = with_error(error, text)
    suffix = f":{origin}" if origin is not None and origin >= 0 else ""
    found = binding_for(fixer, item)
    taken: set[str] = set()
    if extra and found is not None:
        taken = {found[1].stock, *found[1].extra_stocks}
    pick = "adlxk" if extra else "adlpk"
    builder = InlineKeyboardBuilder()
    for index, name in enumerate(stock_names(fixer)):
        if name in taken:
            continue
        builder.row(InlineKeyboardButton(text=f"{_short(stock_label(fixer, name), BUTTON_LIMIT)} · "
                                              f"{stocks.left_text(fixer, name)}",
                                         callback_data=f"{pick}:{item.id}:{index}{suffix}"))
    new = "adlxnew" if extra else "adlnew"
    builder.row(InlineKeyboardButton(text=l10n("ad_btn_new_stock"), callback_data=f"{new}:{item.id}{suffix}"))
    builder.row(InlineKeyboardButton(text=l10n("btn_cancel"), callback_data=f"adl:{item.id}{suffix}"))
    return text, builder.as_markup()


async def _load_item(query: CallbackQuery, fixer, item_id: str):
    """Лот с Playerok (или None — тогда уже показан алерт)."""
    if fixer.account is None:
        await _answer(query, fixer.l10n("ad_offline"), alert=True)
        return None
    try:
        item = await asyncio.to_thread(fixer.account.get_item, id=item_id)
    except Exception as exc:
        logger.warning("[автовыдача] Лот {} не загрузился: {}", item_id, exc)
        await _answer(query, fixer.l10n("it_failed", error=str(exc)[:150]), alert=True)
        return None
    if item is None:
        await _answer(query, fixer.l10n("ad_lot_not_found"), alert=True)
    return item


def _origin(data: str, position: int) -> int | None:
    parts = data.split(":")
    if len(parts) > position:
        with suppress(ValueError):
            return int(parts[position])
    return None


def bind_item(fixer, item, stock: str) -> None:
    """Делает склад основным для лота. Доп. склады лота сохраняются (кроме нового основного)."""
    config = fixer.autodelivery_config
    found = binding_for(fixer, item)
    extras: list[str] = []
    if found is not None:
        extras = [name for name in found[1].extra_stocks if name != stock]
        del config.lots[found[0]]
    binding = binding_from_item(item, stock)
    binding.extra_stocks = extras
    config.lots[item.id] = binding
    stocks.save(fixer)


def add_extra_stock(fixer, item, stock: str) -> bool:
    """Добавляет лоту доп. склад. Лот без привязки — склад становится основным.
    Возвращает True, если склад стал доп., False — если основным."""
    found = binding_for(fixer, item)
    if found is None:
        bind_item(fixer, item, stock)
        return False
    lot = found[1]
    if stock != lot.stock and stock not in lot.extra_stocks:
        lot.extra_stocks.append(stock)
        stocks.save(fixer)
    return stock != lot.stock


def remove_extra_stock(fixer, item, stock: str) -> None:
    found = binding_for(fixer, item)
    if found is not None and stock in found[1].extra_stocks:
        found[1].extra_stocks.remove(stock)
        stocks.save(fixer)


def unbind_item(fixer, item) -> None:
    found = binding_for(fixer, item)
    if found is not None:
        del fixer.autodelivery_config.lots[found[0]]
        stocks.save(fixer)


def create_stock(fixer, name: str) -> str | None:
    """Создаёт склад. Возвращает ошибку строкой или None."""
    l10n = fixer.l10n
    name = " ".join((name or "").split())
    if not name or name.startswith("/") or len(name) > NAME_LIMIT:
        return l10n("ad_bad_stock_name")
    if any(existing.lower() == name.lower() for existing in fixer.autodelivery_config.stocks):
        return l10n("ad_stock_exists", name=html.escape(name))
    fixer.autodelivery_config.stocks[name] = AutoDeliveryStock(file=stocks.new_stock_file(name))
    stocks.save(fixer)
    logger.info("[автовыдача] Создан склад «{}»", name)
    return None


# ----------------------------------------------------------------------
# Список и склад
# ----------------------------------------------------------------------

@router.callback_query(F.data == "ad")
async def cb_list(query: CallbackQuery, fixer, state: FSMContext) -> None:
    await state.clear()
    await _answer(query)
    # Сверка привязок с витриной (новые названия, старые привязки по названию).
    if fixer.account is not None and getattr(fixer, "playerok_connected", False):
        from .items import cache
        with suppress(Exception):
            items = await asyncio.to_thread(cache.get, fixer.account)
            stocks.refresh(fixer, items)
    await safe_edit(query.message, *build_stocks_list(fixer))


async def _stock_or_alert(query: CallbackQuery, fixer, position: int = 2) -> str | None:
    name = stock_by_index(fixer, _int_part(query.data, position))
    if name is None:
        await _answer(query, fixer.l10n("ad_stock_missing"), alert=True)
        await safe_edit(query.message, *build_stocks_list(fixer))
    return name


@router.callback_query(F.data.regexp(r"^ad:s:\d+$"))
async def cb_stock(query: CallbackQuery, fixer, state: FSMContext) -> None:
    await state.clear()
    name = await _stock_or_alert(query, fixer)
    if name is None:
        return
    await _answer(query)
    await safe_edit(query.message, *build_stock_view(fixer, name))


@router.callback_query(F.data.regexp(r"^ad:(inf|dea):\d+$"))
async def cb_toggle(query: CallbackQuery, fixer) -> None:
    name = await _stock_or_alert(query, fixer)
    if name is None:
        return
    conf = fixer.autodelivery_config.stocks[name]
    if query.data.startswith("ad:inf:"):
        conf.infinite = not conf.infinite
    else:
        conf.deactivate_when_empty = not conf.deactivate_when_empty
    stocks.save(fixer)
    await _answer(query)
    await safe_edit(query.message, *build_stock_view(fixer, name))


@router.callback_query(F.data.regexp(r"^ad:al:\d+:\d+$"))
async def cb_add_lot(query: CallbackQuery, fixer) -> None:
    """«➕ Добавить лот» со страницы склада (не только из «🛍 Товаров»)."""
    from .items import cache

    name = await _stock_or_alert(query, fixer)
    if name is None:
        return
    if fixer.account is None:
        await _answer(query, fixer.l10n("ad_offline"), alert=True)
        return
    try:
        items = await asyncio.to_thread(cache.get, fixer.account)
    except Exception as exc:
        logger.warning("[автовыдача] Лоты не загрузились: {}", exc)
        await _answer(query, fixer.l10n("it_failed", error=str(exc)[:150]), alert=True)
        return
    await _answer(query)
    await safe_edit(query.message, *build_add_lot(fixer, name, list(items or []), _int_part(query.data, 3)))


@router.callback_query(F.data.regexp(r"^ad:alp:\d+:[\w-]+$"))
async def cb_add_lot_pick(query: CallbackQuery, fixer) -> None:
    name = await _stock_or_alert(query, fixer)
    if name is None:
        return
    item = await _load_item(query, fixer, query.data.split(":")[3])
    if item is None:
        return
    found = binding_for(fixer, item)
    if found is not None and found[1].stock == name:
        await _answer(query, fixer.l10n("ad_lot_already"), alert=True)
        return
    if found is not None and name in found[1].extra_stocks:
        await _answer(query, fixer.l10n("ad_lot_already_extra"), alert=True)
        return
    # У лота уже есть основной склад — этот становится для него дополнительным.
    if add_extra_stock(fixer, item, name):
        logger.info("[автовыдача] Склад «{}» добавлен лоту «{}» как доп.", name, item.name)
        notice = fixer.l10n("ad_lot_added_extra", name=html.escape(item.name or "?"))
    else:
        logger.info("[автовыдача] Лот «{}» привязан к складу «{}»", item.name, name)
        notice = fixer.l10n("ad_lot_added", name=html.escape(item.name or "?"))
    await _answer(query)
    await safe_edit(query.message, *build_stock_view(fixer, name, notice=notice))


@router.callback_query(F.data.regexp(r"^ad:del:\d+$"))
async def cb_delete_stock(query: CallbackQuery, fixer) -> None:
    name = await _stock_or_alert(query, fixer)
    if name is None:
        return
    l10n = fixer.l10n
    index = stock_index(fixer, name)
    conf = fixer.autodelivery_config.stocks[name]
    text = l10n("ad_delete_confirm", name=html.escape(stock_label(fixer, name)), lots=len(fixer.autodelivery_config.lots_of(name)),
                extra=len(fixer.autodelivery_config.extra_lots_of(name)), file=html.escape(conf.file))
    markup = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=l10n("ad_btn_delete_yes"), callback_data=f"ad:delok:{index}"),
        InlineKeyboardButton(text=l10n("btn_cancel"), callback_data=f"ad:s:{index}"),
    ]])
    await _answer(query)
    await safe_edit(query.message, text, markup)


@router.callback_query(F.data.regexp(r"^ad:delok:\d+$"))
async def cb_delete_stock_ok(query: CallbackQuery, fixer) -> None:
    name = await _stock_or_alert(query, fixer)
    if name is None:
        return
    fixer.autodelivery_config.remove_stock(name)
    stocks.save(fixer)
    logger.info("[автовыдача] Склад «{}» удалён (файл оставлен)", name)
    await _answer(query, fixer.l10n("ad_stock_deleted", name=name))
    await safe_edit(query.message, *build_stocks_list(fixer))


# ----------------------------------------------------------------------
# Новый склад
# ----------------------------------------------------------------------

def _name_prompt(fixer, item_id: str | None, origin: int | None, extra_stock: bool = False):
    """Ввод названия нового склада; для лота — с «📝 Назвать как лот» и возвратом к выбору склада
    (основного или, при `extra_stock`, дополнительного)."""
    l10n = fixer.l10n
    if item_id:
        suffix = f":{origin}" if origin is not None and origin >= 0 else ""
        extra = [InlineKeyboardButton(text=l10n("ad_btn_name_as_lot"), callback_data=f"adlnm:{item_id}{suffix}")]
        back = f"adlx:{item_id}{suffix}" if extra_stock else f"adlon:{item_id}{suffix}"
        return l10n("ad_enter_stock_name"), _back_markup(l10n, back, extra)
    return l10n("ad_enter_stock_name"), _back_markup(l10n, "ad")


@router.callback_query(F.data == "ad:new")
async def cb_new_stock(query: CallbackQuery, fixer, state: FSMContext) -> None:
    await state.set_state(AdInput.name)
    await state.update_data(item_id=None, origin=None, extra=False, since=time.time())
    await remember_panel(state, query.message)
    await _answer(query)
    await safe_edit(query.message, *_name_prompt(fixer, None, None))


@router.callback_query(F.data.startswith("adlnew:") | F.data.startswith("adlxnew:"))
async def cb_new_stock_for_lot(query: CallbackQuery, fixer, state: FSMContext) -> None:
    """«➕ Новый склад» из выбора склада лота: основного (adlnew) или доп. (adlxnew)."""
    item_id = query.data.split(":")[1]
    origin = _origin(query.data, 2)
    extra = query.data.startswith("adlxnew:")
    await state.set_state(AdInput.name)
    await state.update_data(item_id=item_id, origin=origin, extra=extra, since=time.time())
    await remember_panel(state, query.message)
    await _answer(query)
    await safe_edit(query.message, *_name_prompt(fixer, item_id, origin, extra))


async def _finish_new_stock(fixer, state: FSMContext, name: str, item=None) -> tuple[str, object] | str:
    """Создаёт склад; для лота — сразу привязывает. Возвращает экран или текст ошибки."""
    error = create_stock(fixer, name)
    if error:
        return error
    name = " ".join(name.split())
    data = await state.get_data()
    notice = fixer.l10n("ad_stock_created", name=html.escape(name))
    if item is not None:
        if data.get("extra") and add_extra_stock(fixer, item, name):
            notice += "\n" + fixer.l10n("ad_extra_added", stock=html.escape(stock_label(fixer, name)))
        else:
            if not data.get("extra"):
                bind_item(fixer, item, name)
            notice += "\n" + fixer.l10n("ad_lot_enabled", stock=html.escape(stock_label(fixer, name)))
        return build_lot_view(fixer, item, data.get("origin"), notice=notice)
    return build_stock_view(fixer, name, notice=notice)


@router.callback_query(F.data.startswith("adlnm:"))
async def cb_name_as_lot(query: CallbackQuery, fixer, state: FSMContext) -> None:
    item_id = query.data.split(":")[1]
    item = await _load_item(query, fixer, item_id)
    if item is None:
        return
    await _answer(query)
    name = _short(item.name or "", NAME_LIMIT).rstrip("…").strip() or "Склад"
    candidate, number = name, 2
    while any(existing.lower() == candidate.lower() for existing in fixer.autodelivery_config.stocks):
        suffix = f" ({number})"
        candidate, number = name[:NAME_LIMIT - len(suffix)] + suffix, number + 1
    origin = _origin(query.data, 2)
    await state.update_data(origin=origin)
    result = await _finish_new_stock(fixer, state, candidate, item)
    if isinstance(result, str):
        text, markup = _name_prompt(fixer, item_id, origin, bool((await state.get_data()).get("extra")))
        await safe_edit(query.message, with_error(result, text), markup)
        return
    await state.clear()
    await safe_edit(query.message, *result)


async def _input_allowed(message: Message, state: FSMContext) -> dict:
    data = await state.get_data()
    # Reply на уведомление или давно забытое ожидание — не наш ввод: отпускаем дальше.
    if message.reply_to_message is not None or time.time() - data.get("since", 0) > WAIT_SECONDS:
        await state.clear()
        raise SkipHandler()
    return data


@router.message(StateFilter(AdInput.name), F.text)
async def on_stock_name(message: Message, state: FSMContext, fixer) -> None:
    data = await _input_allowed(message, state)
    item = None
    item_id, origin = data.get("item_id"), data.get("origin")
    if item_id and fixer.account is not None:
        with suppress(Exception):
            item = await asyncio.to_thread(fixer.account.get_item, id=item_id)
    result = await _finish_new_stock(fixer, state, message.text or "", item)
    if isinstance(result, str):
        text, markup = _name_prompt(fixer, item_id, origin, bool(data.get("extra")))
        await show_in_panel(message, state, with_error(result, text), markup)
        return
    await show_in_panel(message, state, *result)
    await state.clear()


# ----------------------------------------------------------------------
# Пополнение
# ----------------------------------------------------------------------

@router.callback_query(F.data.regexp(r"^ad:add:\d+$"))
async def cb_add(query: CallbackQuery, fixer, state: FSMContext) -> None:
    name = await _stock_or_alert(query, fixer)
    if name is None:
        return
    await state.set_state(AdInput.items)
    await state.update_data(stock=name, since=time.time())
    await remember_panel(state, query.message)
    await _answer(query)
    await safe_edit(query.message, *_items_prompt(fixer, name))


def _items_prompt(fixer, name: str, notice: str | None = None):
    """Экран пополнения. Обычный склад — остаётся открытым: позиции можно слать по одной
    подряд, «✅ Готово» — к складу. Бесконечный — одна позиция, «Отмена» — к складу."""
    l10n = fixer.l10n
    back = f"ad:s:{stock_index(fixer, name)}"
    if stocks.is_infinite(fixer, name):
        return l10n("ad_send_infinite", name=html.escape(name)), _back_markup(l10n, back)
    text = l10n("ad_send_items", name=html.escape(name), left=stocks.left_text(fixer, name))
    if notice:
        text = notice + "\n\n" + text
    markup = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=l10n("ad_btn_done"), callback_data=back)]])
    return text, markup


async def _finish_items(message: Message, state: FSMContext, fixer, text: str, from_file: bool = False) -> None:
    data = await state.get_data()
    name = data.get("stock")
    l10n = fixer.l10n
    if name not in fixer.autodelivery_config.stocks:
        await show_in_panel(message, state, *build_stocks_list(fixer))
        await state.clear()
        return
    if stocks.is_infinite(fixer, name):
        if not text.strip():
            prompt, markup = _items_prompt(fixer, name)
            await show_in_panel(message, state, with_error(l10n("ad_no_items"), prompt), markup)
            return
        stocks.set_single_item(fixer, name, text)
        await show_in_panel(message, state, *build_stock_view(fixer, name, notice=l10n("ad_item_set")))
        await state.clear()
        return

    if from_file:
        count = stocks.add_items(fixer, name, text)
        added = []
    else:
        added = stocks.add_message(fixer, name, text)
        count = len(added)
    if not count:
        prompt, markup = _items_prompt(fixer, name)
        await show_in_panel(message, state, with_error(l10n("ad_no_items"), prompt), markup)
        return
    if len(added) == 1:
        # Одна позиция — показываем её, чтобы было видно: сохранилось всё сообщение целиком.
        notice = l10n("ad_item_added", number=stocks.size(fixer, name),
                      value=html.escape(_short(added[0], VALUE_LIMIT)))
    else:
        notice = l10n("ad_items_added", count=count, left=stocks.left_text(fixer, name))
    # Режим пополнения остаётся: следующую позицию можно прислать сразу.
    await state.update_data(since=time.time())
    await show_in_panel(message, state, *_items_prompt(fixer, name, notice))


@router.message(StateFilter(AdInput.items), F.document)
async def on_items_document(message: Message, state: FSMContext, fixer) -> None:
    data = await _input_allowed(message, state)
    filename = (message.document.file_name or "").lower()
    mime = (message.document.mime_type or "").lower()
    if not (filename.endswith(".txt") or mime.startswith("text/")):
        prompt, markup = _items_prompt(fixer, data.get("stock", ""))
        await show_in_panel(message, state, with_error(fixer.l10n("ad_bad_file"), prompt), markup)
        return
    file = await message.bot.download(message.document)
    await _finish_items(message, state, fixer, file.read().decode("utf-8", errors="replace"), from_file=True)


@router.message(StateFilter(AdInput.items), F.text)
async def on_items_text(message: Message, state: FSMContext, fixer) -> None:
    await _input_allowed(message, state)
    await _finish_items(message, state, fixer, message.text or "")


# ----------------------------------------------------------------------
# Просмотр и удаление позиций
# ----------------------------------------------------------------------

@router.callback_query(F.data.regexp(r"^ad:v:\d+:\d+$"))
async def cb_view(query: CallbackQuery, fixer, state: FSMContext) -> None:
    await state.clear()
    name = await _stock_or_alert(query, fixer)
    if name is None:
        return
    await _answer(query)
    text, markup, _, _ = build_items_view(fixer, name, _int_part(query.data, 3))
    await safe_edit(query.message, text, markup)


@router.callback_query(F.data.regexp(r"^ad:rm:\d+:\d+$"))
async def cb_delete_mode(query: CallbackQuery, fixer, state: FSMContext) -> None:
    name = await _stock_or_alert(query, fixer)
    if name is None:
        return
    text, markup, items, page = build_items_view(fixer, name, _int_part(query.data, 3), deleting=True)
    await state.set_state(AdInput.delete)
    await state.update_data(stock=name, snapshot=items, page=page, since=time.time())
    await remember_panel(state, query.message)
    await _answer(query)
    await safe_edit(query.message, text, markup)


@router.message(StateFilter(AdInput.delete), F.text)
async def on_delete_number(message: Message, state: FSMContext, fixer) -> None:
    data = await _input_allowed(message, state)
    l10n = fixer.l10n
    name = data.get("stock")
    if name not in fixer.autodelivery_config.stocks:
        await show_in_panel(message, state, *build_stocks_list(fixer))
        await state.clear()
        return
    snapshot: list[str] = data.get("snapshot") or []
    page = data.get("page", 0)
    raw = (message.text or "").strip().rstrip(".")
    notice = None
    if not raw.isdigit() or not 1 <= int(raw) <= len(snapshot):
        text, markup, items, page = build_items_view(fixer, name, page, deleting=True)
        await state.update_data(snapshot=items, page=page, since=time.time())
        await show_in_panel(message, state, with_error(l10n("ad_bad_number", total=len(items)), text), markup)
        return
    number = int(raw)
    value = snapshot[number - 1]
    if stocks.remove_item(fixer, name, value):
        notice = l10n("ad_item_deleted", number=number, value=html.escape(_short(value, VALUE_LIMIT)))
        logger.info("[автовыдача] Со склада «{}» удалена позиция {}", name, number)
    else:
        notice = "⚠️ " + l10n("ad_item_gone", number=number)
    text, markup, items, page = build_items_view(fixer, name, page, deleting=True, notice=notice)
    await state.update_data(snapshot=items, page=page, since=time.time())
    await show_in_panel(message, state, text, markup)


# ----------------------------------------------------------------------
# Лот: включить / сменить склад / выключить
# ----------------------------------------------------------------------

@router.callback_query(F.data.startswith("adl:"))
async def cb_lot(query: CallbackQuery, fixer, state: FSMContext) -> None:
    await state.clear()
    item = await _load_item(query, fixer, query.data.split(":")[1])
    if item is None:
        return
    await _answer(query)
    await safe_edit(query.message, *build_lot_view(fixer, item, _origin(query.data, 2)))


@router.callback_query(F.data.startswith("adlon:"))
async def cb_lot_choose(query: CallbackQuery, fixer, state: FSMContext) -> None:
    await state.clear()
    item = await _load_item(query, fixer, query.data.split(":")[1])
    if item is None:
        return
    await _answer(query)
    await safe_edit(query.message, *build_choose_stock(fixer, item, _origin(query.data, 2)))


@router.callback_query(F.data.startswith("adlpk:"))
async def cb_lot_pick(query: CallbackQuery, fixer) -> None:
    parts = query.data.split(":")
    item = await _load_item(query, fixer, parts[1])
    if item is None:
        return
    stock = stock_by_index(fixer, _int_part(query.data, 2))
    origin = _origin(query.data, 3)
    if stock is None:
        await _answer(query)
        await safe_edit(query.message, *build_choose_stock(fixer, item, origin, fixer.l10n("ad_stock_missing")))
        return
    bind_item(fixer, item, stock)
    logger.info("[автовыдача] Лот «{}» привязан к складу «{}»", item.name, stock)
    await _answer(query)
    await safe_edit(query.message, *build_lot_view(
        fixer, item, origin, notice=fixer.l10n("ad_lot_enabled", stock=html.escape(stock_label(fixer, stock)))))


@router.callback_query(F.data.startswith("adloff:"))
async def cb_lot_off(query: CallbackQuery, fixer) -> None:
    item = await _load_item(query, fixer, query.data.split(":")[1])
    if item is None:
        return
    unbind_item(fixer, item)
    logger.info("[автовыдача] Лот «{}» отвязан от склада", item.name)
    await _answer(query)
    await safe_edit(query.message, *build_lot_view(
        fixer, item, _origin(query.data, 2), notice=fixer.l10n("ad_lot_disabled")))


@router.callback_query(F.data.startswith("adlx:"))
async def cb_lot_choose_extra(query: CallbackQuery, fixer, state: FSMContext) -> None:
    """«➕ Доп. склад»: выбор дополнительного склада лота."""
    await state.clear()
    item = await _load_item(query, fixer, query.data.split(":")[1])
    if item is None:
        return
    await _answer(query)
    await safe_edit(query.message, *build_choose_stock(fixer, item, _origin(query.data, 2), extra=True))


@router.callback_query(F.data.startswith("adlxk:"))
async def cb_lot_pick_extra(query: CallbackQuery, fixer) -> None:
    item = await _load_item(query, fixer, query.data.split(":")[1])
    if item is None:
        return
    stock = stock_by_index(fixer, _int_part(query.data, 2))
    origin = _origin(query.data, 3)
    if stock is None:
        await _answer(query)
        await safe_edit(query.message, *build_choose_stock(fixer, item, origin, fixer.l10n("ad_stock_missing"),
                                                           extra=True))
        return
    label = html.escape(stock_label(fixer, stock))
    if add_extra_stock(fixer, item, stock):
        logger.info("[автовыдача] Склад «{}» добавлен лоту «{}» как доп.", stock, item.name)
        notice = fixer.l10n("ad_extra_added", stock=label)
    else:
        notice = fixer.l10n("ad_lot_enabled", stock=label)
    await _answer(query)
    await safe_edit(query.message, *build_lot_view(fixer, item, origin, notice=notice))


@router.callback_query(F.data.startswith("adlxr:"))
async def cb_lot_remove_extra(query: CallbackQuery, fixer) -> None:
    """«✖️ Убрать» у доп. склада: склад и его позиции остаются, лот просто перестаёт его предлагать."""
    item = await _load_item(query, fixer, query.data.split(":")[1])
    if item is None:
        return
    stock = stock_by_index(fixer, _int_part(query.data, 2))
    notice = None
    if stock is not None:
        remove_extra_stock(fixer, item, stock)
        logger.info("[автовыдача] У лота «{}» убран доп. склад «{}»", item.name, stock)
        notice = fixer.l10n("ad_extra_removed", stock=html.escape(stock_label(fixer, stock)))
    await _answer(query)
    await safe_edit(query.message, *build_lot_view(fixer, item, _origin(query.data, 3), notice=notice))


def _legacy_lot(fixer, query_data: str):
    name = stock_by_index(fixer, _int_part(query_data, 1))
    if name is None:
        return None, None
    lots = fixer.autodelivery_config.lots_of(name)
    index = _int_part(query_data, 2)
    return name, (lots[index] if 0 <= index < len(lots) else None)


@router.callback_query(F.data.regexp(r"^adu:\d+:\d+$"))
async def cb_legacy_lot(query: CallbackQuery, fixer) -> None:
    """Привязка старого формата (по названию), лота нет на витрине: можно только отвязать."""
    l10n = fixer.l10n
    stock, found = _legacy_lot(fixer, query.data)
    if found is None:
        await _answer(query, l10n("ad_stock_missing"), alert=True)
        return
    key, lot = found
    index = stock_index(fixer, stock)
    text = l10n("ad_legacy_title", name=html.escape(lot.name or key), stock=html.escape(stock))
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=l10n("ad_btn_unbind"), callback_data=f"aduok:{query.data[4:]}")],
        nav_row(l10n, f"ad:s:{index}"),
    ])
    await _answer(query)
    await safe_edit(query.message, text, markup)


@router.callback_query(F.data.regexp(r"^aduok:\d+:\d+$"))
async def cb_legacy_unbind(query: CallbackQuery, fixer) -> None:
    stock, found = _legacy_lot(fixer, query.data)
    if found is None:
        await _answer(query, fixer.l10n("ad_stock_missing"), alert=True)
        return
    del fixer.autodelivery_config.lots[found[0]]
    stocks.save(fixer)
    await _answer(query, fixer.l10n("ad_lot_disabled"))
    await safe_edit(query.message, *build_stock_view(fixer, stock))


# ----------------------------------------------------------------------
# Уведомления «Товар не выдан» / «Выдача прервалась»
# ----------------------------------------------------------------------

def _with_outcome(message: Message, line: str) -> str:
    """Текст уведомления: всё до разделителя ━━━, затем итог."""
    text = message.html_text if message.text or message.caption else ""
    head = text.split(SEPARATOR)[0].rstrip("\n")
    return f"{head}\n{SEPARATOR}\n{line}"


def _close_markup(l10n) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=l10n("btn_close"), callback_data="close")]])


@router.callback_query(F.data.regexp(r"^adn:(give|again):[\w-]+$"))
async def cb_notify_give(query: CallbackQuery, fixer) -> None:
    from .deals_in_work import deliver_from_stock

    l10n = fixer.l10n
    _, action, deal_id = query.data.split(":")
    if fixer.account is None or not getattr(fixer, "playerok_connected", False):
        await _answer(query, l10n("deal_confirm_offline"), alert=True)
        return
    try:
        deal = await asyncio.to_thread(fixer.account.get_deal, deal_id)
    except Exception as exc:
        await _answer(query, l10n("dw_give_failed", error=str(exc)[:150]), alert=True)
        return
    chat_id = getattr(getattr(deal, "chat", None), "id", None)
    if not chat_id:
        await _answer(query, l10n("dw_give_no_chat"), alert=True)
        return
    result, error = await asyncio.to_thread(deliver_from_stock, fixer, deal, chat_id, action == "again")
    if result == "doubtful":
        await _answer(query, l10n("dw_give_doubtful"), alert=True)
        await _notify_doubtful(fixer, deal_id, error)
        return
    if result == "failed":
        await _answer(query, l10n("dw_give_failed", error=(error or "?")[:150]), alert=True)
        return
    await _answer(query, l10n("dw_give_" + result), alert=True)
    if result in ("ok", "given"):
        line = l10n("adn_given") if result == "ok" else l10n("dw_give_given")
        await safe_edit(query.message, _with_outcome(query.message, line), _close_markup(l10n))


async def _notify_doubtful(fixer, deal_id: str, error: str | None) -> None:
    notifier = getattr(fixer, "notifier", None)
    if notifier is None:
        return
    try:
        await notifier.notify_delivery_interrupted(deal_id, None, error=error or "?")
    except Exception:
        logger.exception("[автовыдача] Не удалось отправить «Выдача под вопросом» по сделке {}", deal_id)


def _held_record(fixer, deal_id: str):
    """(менеджер, журнал, запись) — если позиция по сделке ещё закреплена за ней."""
    manager = getattr(fixer, "autodelivery_manager", None)
    ledger = getattr(manager, "ledger", None)
    record = ledger.get_record(deal_id) if ledger is not None else None
    return manager, ledger, record


@router.callback_query(F.data.regexp(r"^adn:resend:[\w-]+$"))
async def cb_notify_resend(query: CallbackQuery, fixer) -> None:
    """«🔁 Отправить ещё раз» — та же позиция, что закреплена за сделкой (не новая со склада)."""
    from playerokapi.autodelivery import send_delivery

    l10n = fixer.l10n
    deal_id = query.data.split(":")[2]
    manager, ledger, record = await asyncio.to_thread(_held_record, fixer, deal_id)
    if not record or not record.get("item"):
        await _answer(query, l10n("adn_no_item"), alert=True)
        return
    if record["state"] not in ("reserved", "doubtful"):
        await _answer(query, l10n("adn_already_done", state=record["state"]), alert=True)
        return
    if fixer.account is None or not getattr(fixer, "playerok_connected", False):
        await _answer(query, l10n("deal_confirm_offline"), alert=True)
        return
    try:
        deal = await asyncio.to_thread(fixer.account.get_deal, deal_id)
    except Exception as exc:
        await _answer(query, l10n("adn_resend_failed", error=str(exc)[:150]), alert=True)
        return
    chat_id = getattr(getattr(deal, "chat", None), "id", None)
    if not chat_id:
        await _answer(query, l10n("dw_give_no_chat"), alert=True)
        return
    text = manager.format_delivery_text(record["item"])
    result, error = await asyncio.to_thread(send_delivery, fixer.account, chat_id, text)
    if result == "doubtful":
        await _answer(query, l10n("adn_still_doubtful"), alert=True)
        return
    if result != "sent":
        await _answer(query, l10n("adn_resend_failed", error=(error or "?")[:150]), alert=True)
        return
    await asyncio.to_thread(ledger.mark_sent, deal_id)
    with suppress(Exception):
        manager.note_result(deal_id, "sent")
    logger.info("[автовыдача] Позиция по сделке {} отправлена покупателю ещё раз", deal_id)
    await _answer(query)
    await safe_edit(query.message, _with_outcome(query.message, l10n("adn_resent")), _close_markup(l10n))


@router.callback_query(F.data.regexp(r"^adn:restore:[\w-]+$"))
async def cb_notify_restore(query: CallbackQuery, fixer) -> None:
    """«↩️ Вернуть на склад» — товар не дошёл: закреплённая позиция возвращается в начало склада."""
    l10n = fixer.l10n
    deal_id = query.data.split(":")[2]
    manager, ledger, record = await asyncio.to_thread(_held_record, fixer, deal_id)
    if not record or not record.get("item"):
        await _answer(query, l10n("adn_no_item"), alert=True)
        return
    if record["state"] not in ("reserved", "doubtful"):
        await _answer(query, l10n("adn_already_done", state=record["state"]), alert=True)
        return
    stock = record.get("stock") or record.get("item_name")
    try:
        await asyncio.to_thread(manager.restore, stock, record["item"])
    except Exception as exc:
        await _answer(query, l10n("adn_resend_failed", error=str(exc)[:150]), alert=True)
        return
    await asyncio.to_thread(ledger.mark_restored, deal_id)
    logger.info("[автовыдача] Позиция по сделке {} возвращена на склад {!r}", deal_id, stock)
    await _answer(query)
    await safe_edit(query.message, _with_outcome(query.message, l10n("adn_restored", stock=html.escape(stock or "?"))),
                    _close_markup(l10n))


@router.callback_query(F.data.regexp(r"^adn:done:[\w-]+$"))
async def cb_notify_done(query: CallbackQuery, fixer) -> None:
    l10n = fixer.l10n
    deal_id = query.data.split(":")[2]
    ledger = getattr(getattr(fixer, "autodelivery_manager", None), "ledger", None)
    if ledger is not None:
        ledger.mark_sent(deal_id)
    logger.info("[автовыдача] Прерванная выдача по сделке {} отмечена выданной", deal_id)
    await _answer(query)
    await safe_edit(query.message, _with_outcome(query.message, l10n("adn_marked")), _close_markup(l10n))
