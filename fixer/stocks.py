"""Склады автовыдачи: остатки, привязка сделки к складу, сохранение конфига.

Функции принимают объект `fixer` (ядро `Fixer` или его заглушку в тестах) и не требуют
от него ничего, кроме `autodelivery_config`, `autodelivery_manager` и `account`.
"""
from __future__ import annotations

import os
import re

from loguru import logger

from playerokapi.autodelivery import STOCK_DELIMITER, AutoDeliveryManager, parse_stock_text

from .autodelivery_binding import has_fingerprint, match_item, refresh_bindings
from .settings import STORAGE_DIR, save_autodelivery_config

#: Порог «на складе осталось мало» (у бесконечных складов не действует).
LOW_STOCK_THRESHOLD = 10
#: Папка, где бот сам создаёт файлы складов.
STOCK_DIR = os.path.join(STORAGE_DIR, "stock")


def _matches(fixer) -> dict:
    cache = getattr(fixer, "_delivery_matches", None)
    if cache is None:
        cache = {}
        try:
            fixer._delivery_matches = cache
        except Exception:
            pass
    return cache


def low_warned(fixer) -> set:
    warned = getattr(fixer, "stock_low_warned", None)
    if warned is None:
        warned = set()
        fixer.stock_low_warned = warned
    return warned


def apply(fixer) -> None:
    """Склады из конфига → менеджер автовыдачи; сбрасывает запомненные привязки сделок."""
    _matches(fixer).clear()
    manager = getattr(fixer, "autodelivery_manager", None)
    if manager is not None:
        stocks = fixer.autodelivery_config.stocks
        manager.stock_paths = {name: stock.file for name, stock in stocks.items()}
        manager.infinite = {name for name, stock in stocks.items() if stock.infinite}


def save(fixer) -> None:
    save_autodelivery_config(fixer.autodelivery_config)
    apply(fixer)


# ----------------------------------------------------------------------
# Остатки
# ----------------------------------------------------------------------

def read_items(fixer, stock: str) -> list[str]:
    conf = fixer.autodelivery_config.stocks.get(stock)
    if conf is None:
        return []
    try:
        with open(conf.file, "r", encoding="utf-8") as f:
            return parse_stock_text(f.read())
    except OSError:
        return []


def size(fixer, stock: str) -> int:
    manager = getattr(fixer, "autodelivery_manager", None)
    if manager is not None and stock in getattr(manager, "stock_paths", {}):
        return manager.get_stock_size(stock)
    return len(read_items(fixer, stock))


def is_infinite(fixer, stock: str) -> bool:
    conf = fixer.autodelivery_config.stocks.get(stock)
    return bool(conf is not None and conf.infinite)


def size_text(fixer, stock: str) -> str:
    """Остаток для экранов: число или ♾ у бесконечного склада."""
    count = size(fixer, stock)
    if is_infinite(fixer, stock):
        return "♾" if count > 0 else "0"
    return str(count)


def left_text(fixer, stock: str) -> str:
    """Остаток с единицей: «42 шт.» или «♾»."""
    if is_infinite(fixer, stock):
        return size_text(fixer, stock)
    return fixer.l10n("ad_left", count=size(fixer, stock))


def check_low(fixer, stock: str) -> int | None:
    """Остаток, если о нём пора предупредить «осталось мало» (один раз до пополнения), иначе None."""
    if is_infinite(fixer, stock) or stock not in fixer.autodelivery_config.stocks:
        return None
    count = size(fixer, stock)
    warned = low_warned(fixer)
    if count > LOW_STOCK_THRESHOLD:
        warned.discard(stock)
        return None
    if count == 0 or stock in warned:
        return None
    warned.add(stock)
    return count


def after_refill(fixer, stock: str) -> None:
    """После пополнения: остаток снова выше порога — предупреждение снова «взведено»."""
    if size(fixer, stock) > LOW_STOCK_THRESHOLD:
        low_warned(fixer).discard(stock)


# ----------------------------------------------------------------------
# Правка склада (через менеджер автовыдачи — под его блокировкой, — а без подключения
# к Playerok через временный менеджер на тот же файл)
# ----------------------------------------------------------------------

_offline_manager = AutoDeliveryManager(ledger_path=None)


def _manager_for(fixer, stock: str) -> AutoDeliveryManager:
    manager = getattr(fixer, "autodelivery_manager", None)
    if manager is not None and stock in getattr(manager, "stock_paths", {}):
        return manager
    conf = fixer.autodelivery_config.stocks[stock]
    _offline_manager.stock_paths[stock] = conf.file
    return _offline_manager


def add_items(fixer, stock: str, text: str) -> int:
    """Позиции из файла: построчно или блоками через `---`."""
    count = _manager_for(fixer, stock).add_stock(stock, text)
    after_refill(fixer, stock)
    return count


def message_items(text: str) -> list[str]:
    """Позиции из сообщения: всё сообщение — одна позиция (со всеми строками и пояснениями —
    его целиком получит покупатель). Несколько позиций одним сообщением — через строку `---`."""
    if any(line.strip() == STOCK_DELIMITER for line in (text or "").splitlines()):
        return parse_stock_text(text)
    return [text.strip()] if text and text.strip() else []


def add_message(fixer, stock: str, text: str) -> list[str]:
    """Пополнение склада сообщением (см. `message_items`). Возвращает добавленные позиции."""
    items = message_items(text)
    if items:
        _manager_for(fixer, stock).add_stock_items(stock, items)
        after_refill(fixer, stock)
    return items


def set_single_item(fixer, stock: str, text: str) -> None:
    """Бесконечный склад: текст целиком — одна позиция (многострочная тоже)."""
    _manager_for(fixer, stock).replace_stock(stock, [text])


def remove_item(fixer, stock: str, value: str) -> bool:
    return _manager_for(fixer, stock).remove_item(stock, value)


# ----------------------------------------------------------------------
# Создание склада
# ----------------------------------------------------------------------

def _safe_filename(name: str) -> str:
    cleaned = re.sub(r"[^\w-]+", "_", name, flags=re.UNICODE).strip("_")
    return (cleaned or "stock")[:60]


def new_stock_file(name: str) -> str:
    """Свободный путь для файла нового склада в storage/stock (файл создаётся пустым)."""
    os.makedirs(STOCK_DIR, exist_ok=True)
    base = _safe_filename(name)
    path = os.path.join(STOCK_DIR, f"{base}.txt")
    number = 2
    while os.path.exists(path):
        path = os.path.join(STOCK_DIR, f"{base}_{number}.txt")
        number += 1
    open(path, "w", encoding="utf-8").close()
    return path


# ----------------------------------------------------------------------
# Привязка сделки к складу
# ----------------------------------------------------------------------

def resolve_delivery(fixer, deal, fetch: bool = True):
    """Привязка лота сделки к складу (`autodelivery_binding.Match`) или `None`.

    Если в сделке нет ни даты создания лота, ни картинки (так бывает у сделок из списка),
    при `fetch=True` сделка дозапрашивается целиком — синхронно, звать не из event loop.
    """
    cache = _matches(fixer)
    deal_id = getattr(deal, "id", None)
    if deal_id and deal_id in cache:
        return cache[deal_id]
    item = getattr(deal, "item", None)
    if not fixer.autodelivery_config.lots:
        return None
    account = getattr(fixer, "account", None)
    if fetch and deal_id and account is not None and (item is None or not has_fingerprint(item)):
        try:
            full = account.get_deal(deal_id)
            if full is not None and getattr(full, "item", None) is not None:
                item = full.item
        except Exception as exc:
            logger.warning("Не удалось дозапросить сделку {} для автовыдачи: {}", deal_id, exc)
    match = match_item(fixer.autodelivery_config, item)
    if deal_id and (fetch or match is not None):
        cache[deal_id] = match
    return match


def stock_for_deal(fixer, deal, fetch: bool = False) -> str | None:
    """Склад сделки: из журнала выдач (если по ней уже выдавали), иначе по привязке."""
    manager = getattr(fixer, "autodelivery_manager", None)
    ledger = getattr(manager, "ledger", None)
    deal_id = getattr(deal, "id", None)
    if ledger is not None and deal_id:
        try:
            recorded = ledger.get_stock(deal_id)
        except Exception:
            recorded = None
        if recorded and recorded in fixer.autodelivery_config.stocks:
            return recorded
    match = resolve_delivery(fixer, deal, fetch=fetch)
    if match is not None and match.stock in fixer.autodelivery_config.stocks:
        return match.stock
    return None


def extra_stocks_for_deal(fixer, deal, fetch: bool = False) -> list[str]:
    """Доп. склады лота сделки (выдача с них — только вручную). Пусто — если лот не привязан
    или это «двойник»."""
    match = resolve_delivery(fixer, deal, fetch=fetch)
    if match is None or not match.exact:
        return []
    known = fixer.autodelivery_config.stocks
    return [name for name in match.lot.extra_stocks if name in known]


def refresh(fixer, items) -> None:
    """Сверяет привязки с лотами витрины (новые названия, картинки, старый формат)."""
    try:
        if refresh_bindings(fixer.autodelivery_config, items):
            save(fixer)
            logger.info("Привязки автовыдачи обновлены по витрине")
    except Exception:
        logger.exception("Не удалось сверить привязки автовыдачи с витриной")
