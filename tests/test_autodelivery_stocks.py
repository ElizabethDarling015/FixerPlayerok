"""Автовыдача: склады, привязка лота по дате создания/картинке, итоги выдачи, экраны."""
from __future__ import annotations

import asyncio
import sqlite3
from types import SimpleNamespace

from playerokapi.autodelivery import AutoDeliveryManager
from playerokapi.common.enums import ItemDealDirections
from playerokapi.delivery_ledger import DeliveryLedger
from playerokapi.updater import events
from playerokapi.updater.runner import Runner

from fixer import stocks
from fixer.autodelivery_binding import match_item, normalize_name, refresh_bindings
from fixer.settings import AutoDeliveryConfig, AutoDeliveryLot, AutoDeliveryStock
from fixer.tg.handlers import autodelivery as ad
from fixer.tg.notifications import Notifier

from fixer_helpers import FakeTgBot, make_chat, make_fixer

CREATED = "2026-09-22T07:28:36.123Z"


def item(name="⚡️ GoLand — Лицензия навсегда", created=CREATED, image="img-go", item_id="copy-1"):
    return SimpleNamespace(id=item_id, name=name, created_at=created,
                           attachments=[SimpleNamespace(id=image)] if image else [])


def config_with(lot: AutoDeliveryLot, stock="GoLand") -> AutoDeliveryConfig:
    return AutoDeliveryConfig(stocks={stock: AutoDeliveryStock(file="x.txt")}, lots={lot.item_id or lot.name: lot})


def bound(**overrides) -> AutoDeliveryLot:
    data = dict(stock="GoLand", name="⚡️ GoLand — Лицензия навсегда", item_id="orig-1",
                created_at=CREATED, image_id="img-go")
    data.update(overrides)
    return AutoDeliveryLot(**data)


# ----------------------------------------------------------------------
# Привязка
# ----------------------------------------------------------------------

def test_sold_copy_found_by_created_at_even_after_rename():
    config = config_with(bound())
    match = match_item(config, item(name="🐹 GoLand — Бессрочная лицензия", image="other"))
    assert match is not None and match.exact and match.stock == "GoLand"


def test_image_used_when_created_at_missing():
    config = config_with(bound())
    match = match_item(config, item(name="переименован", created=None))
    assert match is not None and match.exact


def test_other_card_with_same_name_is_twin_not_delivered():
    config = config_with(bound())
    match = match_item(config, item(created="2026-10-01T00:00:00.000Z", image="new-img"))
    assert match is not None and not match.exact


def test_legacy_binding_by_name_ignores_invisible_emoji_chars_and_case():
    config = config_with(AutoDeliveryLot(stock="GoLand", name="⚡ goland — лицензия навсегда"))
    match = match_item(config, item())
    assert match is not None and match.exact
    assert normalize_name("⚡️  A") == normalize_name("⚡ a")


def test_refresh_upgrades_legacy_binding_and_follows_rename():
    config = AutoDeliveryConfig(stocks={"S": AutoDeliveryStock(file="x.txt")},
                                lots={"Лот": AutoDeliveryLot(stock="S", name="Лот")})
    storefront = SimpleNamespace(id="it-1", name="Лот", created_at=CREATED, attachment=SimpleNamespace(id="img"))
    assert refresh_bindings(config, [storefront]) is True
    lot = config.lots["it-1"]
    assert (lot.item_id, lot.created_at, lot.image_id) == ("it-1", CREATED, "img")
    storefront.name = "Новое название"
    assert refresh_bindings(config, [storefront]) is True and config.lots["it-1"].name == "Новое название"
    assert refresh_bindings(config, [storefront]) is False


# ----------------------------------------------------------------------
# Менеджер, журнал, Runner
# ----------------------------------------------------------------------

def test_infinite_stock_is_not_consumed(tmp_path):
    path = tmp_path / "s.txt"
    path.write_text("https://link\n", encoding="utf-8")
    manager = AutoDeliveryManager(config={"S": str(path)}, ledger_path=None)
    manager.infinite = {"S"}
    assert manager.reserve("S") == "https://link" and manager.reserve("S") == "https://link"
    manager.restore("S", "https://link")
    assert path.read_text(encoding="utf-8") == "https://link\n"


def test_remove_item_by_value(tmp_path):
    path = tmp_path / "s.txt"
    path.write_text("a\nb\nc\n", encoding="utf-8")
    manager = AutoDeliveryManager(config={"S": str(path)}, ledger_path=None)
    assert manager.remove_item("S", "b") is True
    assert path.read_text(encoding="utf-8") == "a\nc\n"
    assert manager.remove_item("S", "b") is False


def test_old_ledger_gets_stock_column(tmp_path):
    db = tmp_path / "l.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE deliveries (deal_id TEXT PRIMARY KEY, state TEXT NOT NULL, "
                 "item_name TEXT, updated_at REAL NOT NULL)")
    conn.commit()
    conn.close()
    ledger = DeliveryLedger(str(db))
    ledger.mark_reserved("d1", "Лот", "Склад")
    assert ledger.get_stock("d1") == "Склад" and ledger.get_state("d1") == "reserved"


class _MarkupBot(FakeTgBot):
    def __init__(self):
        super().__init__()
        self.markups = []

    async def send_message(self, chat_id, text, reply_markup=None, **kwargs):
        self.markups.append(reply_markup)
        return await super().send_message(chat_id, text, **kwargs)


class _Account:
    def __init__(self, fail=False):
        self.sent, self.fail = [], fail

    def send_message(self, chat_id, text):
        if self.fail:
            raise RuntimeError("timeout")
        self.sent.append((chat_id, text))

    def get_chat_messages(self, chat_id, count=15):
        return SimpleNamespace(messages=[])  # чат проверен — сообщения нет


def _paid(deal_item):
    deal = SimpleNamespace(id="deal-1", item=deal_item, chat=SimpleNamespace(id="chat-1"),
                           direction=ItemDealDirections.OUT)
    return events.ItemPaidEvent(None, make_chat(), None, deal)


class _ResolvingManager(AutoDeliveryManager):
    def __init__(self, binding, **kwargs):
        super().__init__(**kwargs)
        self.binding = binding

    def resolve_stock(self, deal):
        match = match_item(self.binding, deal.item)
        if match is None:
            return None
        if not match.exact:
            self.note_result(deal.id, "twin")
            return None
        return match.stock


def test_runner_delivers_from_bound_stock_and_records_result(tmp_path):
    path = tmp_path / "s.txt"
    path.write_text("KEY-1\nKEY-2\n", encoding="utf-8")
    manager = _ResolvingManager(config_with(bound()), config={"GoLand": str(path)},
                                delivery_text_template="{item}", ledger_path=str(tmp_path / "l.db"))
    account = _Account()
    runner = Runner(account, autodelivery_manager=manager)
    runner._handle_autodelivery(_paid(item(name="переименованный лот")))
    assert account.sent == [("chat-1", "KEY-1")]
    assert manager.results["deal-1"] == ("sent", None)
    assert manager.ledger.get_stock("deal-1") == "GoLand"


def test_runner_twin_and_failure_are_recorded(tmp_path):
    path = tmp_path / "s.txt"
    path.write_text("KEY-1\n", encoding="utf-8")
    manager = _ResolvingManager(config_with(bound()), config={"GoLand": str(path)},
                                delivery_text_template="{item}", ledger_path=None)
    runner = Runner(_Account(), autodelivery_manager=manager)
    runner._handle_autodelivery(_paid(item(created="2026-10-01T00:00:00Z", image="x")))
    assert manager.results["deal-1"] == ("twin", None)

    manager.results.clear()
    runner = Runner(_Account(fail=True), autodelivery_manager=manager)
    runner.delivery_verify_delays = (0, 0)
    runner._handle_autodelivery(_paid(item()))
    assert manager.results["deal-1"] == ("failed", "timeout")
    assert path.read_text(encoding="utf-8") == "KEY-1\n"  # вернулся на склад


# ----------------------------------------------------------------------
# Уведомления
# ----------------------------------------------------------------------

def _notifier(results, size=5):
    fixer = make_fixer()
    fixer.autodelivery_config = config_with(bound())
    fixer.autodelivery_manager = SimpleNamespace(results=results, ledger=None, stock_paths={"GoLand": "x.txt"},
                                                 get_stock_size=lambda name: size)
    fixer.account.get_deal = lambda deal_id: None
    bot = _MarkupBot()
    return Notifier(fixer, bot, SimpleNamespace(all_ids={1})), fixer, bot


def _deal():
    return SimpleNamespace(id="deal-1", item=item(), user=SimpleNamespace(username="buyer"),
                           raw_status=SimpleNamespace(name="PAID"))


def test_low_stock_warned_once_until_refill():
    notifier, fixer, bot = _notifier({"deal-1": ("sent", None)}, size=10)
    asyncio.run(notifier._notify_delivery_outcome(_deal()))
    assert any("мало товара" in text for _, text in bot.sent)
    bot.sent.clear()
    notifier._delivery_notified.clear()
    asyncio.run(notifier._notify_delivery_outcome(_deal()))
    assert not any("мало товара" in text for _, text in bot.sent)


def test_not_delivered_notification_has_close_and_give():
    notifier, fixer, bot = _notifier({"deal-1": ("empty", None)})
    asyncio.run(notifier._notify_delivery_outcome(_deal()))
    text = bot.sent[-1][1]
    assert "Товар не выдан" in text and "склад «GoLand» пуст" in text and "buyer" in text
    assert "\n\n━" not in text
    callbacks = [b.callback_data for row in bot.markups[-1].inline_keyboard for b in row]
    assert callbacks == ["close", "adn:give:deal-1"]


# ----------------------------------------------------------------------
# Экраны
# ----------------------------------------------------------------------

def _callbacks(markup):
    return [b.callback_data for row in markup.inline_keyboard for b in row]


def _fixer_with_stock(tmp_path, content="a\nb\nc\n"):
    fixer = make_fixer()
    path = tmp_path / "s.txt"
    path.write_text(content, encoding="utf-8")
    fixer.autodelivery_config = AutoDeliveryConfig(
        stocks={"Gemini": AutoDeliveryStock(file=str(path))},
        lots={"it-1": AutoDeliveryLot(stock="Gemini", name="Лот 1", item_id="it-1"),
              "Старый": AutoDeliveryLot(stock="Gemini", name="Старый")})
    return fixer, path


def test_stocks_list_and_stock_view(tmp_path):
    fixer, _ = _fixer_with_stock(tmp_path)
    text, markup = ad.build_stocks_list(fixer)
    # «Склад 1 (Gemini)» — и полные названия привязанных лотов, каждый своей строкой.
    assert "📦 <b>Склад 1 (Gemini)</b> — 3 шт.\n🎁 Лот 1\n🎁 Старый" in text
    assert "ad:s:0" in _callbacks(markup) and "ad:new" in _callbacks(markup)
    assert [b.text for row in markup.inline_keyboard for b in row][0] == "Склад 1 (Gemini)"
    text, markup = ad.build_stock_view(fixer, "Gemini")
    callbacks = _callbacks(markup)
    assert {"ad:v:0:0", "ad:add:0", "ad:inf:0", "ad:dea:0", "ad:del:0", "adl:it-1:0", "adu:0:1"} <= set(callbacks)
    assert text.startswith("📦 <b>Склад 1 (Gemini)</b>")
    assert "\n\n━" not in text
    # «➕ Добавить лот» и «🗑 Удалить склад» — одним рядом.
    assert [[b.callback_data for b in row] for row in markup.inline_keyboard if "ad:del:0" in
            [b.callback_data for b in row]] == [["ad:al:0:0", "ad:del:0"]]


def test_stocks_numbered_in_creation_order(tmp_path, monkeypatch):
    """Склады нумеруются в порядке создания, а не по алфавиту; пустой — «лотов нет»."""
    fixer, _ = _fixer_with_stock(tmp_path)
    monkeypatch.setattr(stocks, "STOCK_DIR", str(tmp_path / "stock"))
    monkeypatch.setattr(stocks, "save", lambda fixer: stocks.apply(fixer))
    assert ad.create_stock(fixer, "ЧатГПТ") is None
    assert ad.create_stock(fixer, "Аккаунты") is None
    text, markup = ad.build_stocks_list(fixer)
    labels = [b.text for row in markup.inline_keyboard for b in row][:3]
    assert labels == ["Склад 1 (Gemini)", "Склад 2 (ЧатГПТ)", "Склад 3 (Аккаунты)"]
    assert "📦 <b>Склад 3 (Аккаунты)</b> — 0 шт.\n<i>лотов нет</i>" in text


def test_add_lot_from_stock(tmp_path, monkeypatch):
    """«➕ Добавить лот» со склада: список лотов с отметками, выбор привязывает лот к складу."""
    import asyncio

    from fixer.tg.handlers import items as items_panel

    fixer, _ = _fixer_with_stock(tmp_path)
    monkeypatch.setattr(stocks, "STOCK_DIR", str(tmp_path / "stock"))
    monkeypatch.setattr(stocks, "save", lambda fixer: stocks.apply(fixer))
    assert ad.create_stock(fixer, "ЧатГПТ") is None
    new_lot = item(item_id="it-9", name="ЧатГПТ PLUS", created="2026-11-01T00:00:00Z", image="g")
    bound_lot = item(item_id="it-1", name="Лот 1")
    for lot_ in (new_lot, bound_lot):
        lot_.price, lot_.status = 1199, "APPROVED"
    text, markup = ad.build_add_lot(fixer, "ЧатГПТ", [bound_lot, new_lot], 0)
    buttons = [(b.text, b.callback_data) for row in markup.inline_keyboard for b in row]
    assert buttons[0][0].startswith("📦1 ") and buttons[0][1] == "ad:alp:1:it-1"  # привязан к складу 1
    assert not buttons[1][0].startswith(("📦", "✅")) and buttons[1][1] == "ad:alp:1:it-9"
    assert "Склад 2 (ЧатГПТ)" in text

    fixer.account.get_item = lambda id=None, slug=None: new_lot

    class Msg:
        edits = []

        async def edit_text(self, text, reply_markup=None, **k):
            self.edits.append(text)

    class Query:
        data = "ad:alp:1:it-9"
        message = Msg()

        async def answer(self, *a, **k):
            pass

    asyncio.run(ad.cb_add_lot_pick(Query(), fixer))
    assert [key for key, _ in fixer.autodelivery_config.lots_of("ЧатГПТ")] == ["it-9"]
    assert Query.message.edits[-1].startswith("✅ Лот привязан: ЧатГПТ PLUS")


def test_items_view_numbers_and_delete_by_number(tmp_path):
    fixer, path = _fixer_with_stock(tmp_path)
    text, markup, items, _ = ad.build_items_view(fixer, "Gemini", 0, deleting=True)
    assert "2. <code>b</code>" in text and items == ["a", "b", "c"]
    assert stocks.remove_item(fixer, "Gemini", items[1]) is True
    text, _, items, _ = ad.build_items_view(fixer, "Gemini", 0)
    assert "2. <code>c</code>" in text  # нумерация сдвинулась
    assert path.read_text(encoding="utf-8") == "a\nc\n"


def test_create_stock_rejects_duplicates(tmp_path, monkeypatch):
    fixer, _ = _fixer_with_stock(tmp_path)
    monkeypatch.setattr(stocks, "STOCK_DIR", str(tmp_path / "stock"))
    monkeypatch.setattr(stocks, "save", lambda fixer: stocks.apply(fixer))
    assert ad.create_stock(fixer, "gemini") is not None
    assert ad.create_stock(fixer, "JetBrains ссылка") is None
    assert (tmp_path / "stock" / "JetBrains_ссылка.txt").exists()


def test_lot_view_binding_and_warnings(tmp_path, monkeypatch):
    fixer, _ = _fixer_with_stock(tmp_path)
    monkeypatch.setattr(stocks, "save", lambda fixer: stocks.apply(fixer))
    lot = SimpleNamespace(id="it-9", name="Новый креатив", created_at=CREATED, attachments=[],
                          status=SimpleNamespace(name="APPROVED"), data_fields=[], comment="ссылка")
    text, markup = ad.build_lot_view(fixer, lot)
    assert "выключена" in text and "Комментарий" in text
    assert _callbacks(markup)[0] == "adlon:it-9" and "it:v:it-9" in _callbacks(markup)
    ad.bind_item(fixer, lot, "Gemini")
    assert fixer.autodelivery_config.lots["it-9"].created_at == CREATED
    text, markup = ad.build_lot_view(fixer, lot, origin=0)
    assert "включена" in text and "ad:s:0" in _callbacks(markup)
    ad.unbind_item(fixer, lot)
    assert "it-9" not in fixer.autodelivery_config.lots


GPT_ENTRY = ("Используйте эти данные чтобы сразу войти на ваш личный аккаунт ЧатГПТ (на почту входить не нужно).\n"
             "Email - buyer@example.com\n"
             "Passw - Secret@@\n"
             "Скажите когда будете входить, чтобы я вам переслал код от двухфакторки.")


def test_message_is_one_entry_with_all_lines():
    assert stocks.message_items(GPT_ENTRY) == [GPT_ENTRY]
    assert stocks.message_items("  \n ") == []
    assert stocks.message_items("логин1\nпароль1\n---\nлогин2\nпароль2") == ["логин1\nпароль1", "логин2\nпароль2"]


def test_refill_by_messages_stays_open_and_keeps_whole_text(tmp_path):
    from aiogram.fsm.context import FSMContext
    from aiogram.fsm.storage.base import StorageKey
    from aiogram.fsm.storage.memory import MemoryStorage

    fixer, path = _fixer_with_stock(tmp_path, "")
    state = FSMContext(MemoryStorage(), StorageKey(bot_id=1, chat_id=1, user_id=1))
    edits = []

    class Bot:
        async def edit_message_text(self, text, chat_id, message_id, reply_markup=None):
            edits.append((text, reply_markup))

    class Panel:
        chat, message_id = SimpleNamespace(id=1), 7

        async def edit_text(self, text, reply_markup=None):
            edits.append((text, reply_markup))

    class UserMessage:
        def __init__(self, text):
            self.text, self.bot, self.reply_to_message, self.deleted = text, Bot(), None, False

        async def delete(self):
            self.deleted = True

        async def answer(self, text, reply_markup=None):
            raise AssertionError("новое сообщение: " + text)

    class Query:
        data, message = "ad:add:0", Panel()

        async def answer(self, *args, **kwargs):
            pass

    asyncio.run(ad.cb_add(Query(), fixer, state))
    asyncio.run(ad.on_items_text(UserMessage(GPT_ENTRY), state, fixer))
    text, markup = edits[-1]
    assert text.startswith("✅ Добавлена позиция 1:") and "Passw - Secret@@" in text
    assert markup.inline_keyboard[0][0].callback_data == "ad:s:0"  # «✅ Готово»
    assert asyncio.run(state.get_state()) is not None                 # можно слать следующую
    asyncio.run(ad.on_items_text(UserMessage("второй аккаунт\nпароль"), state, fixer))
    assert stocks.read_items(fixer, "Gemini") == [GPT_ENTRY, "второй аккаунт\nпароль"]
