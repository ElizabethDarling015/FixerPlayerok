"""Доп. склады лота: привязка, экраны, «📦 Выдать доп.» под «Новой сделкой» и в «Сделках в работе»."""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

from playerokapi.autodelivery import AutoDeliveryManager

from fixer import stocks
from fixer.settings import AutoDeliveryConfig, AutoDeliveryLot, AutoDeliveryStock
from fixer.tg.handlers import autodelivery as ad
from fixer.tg.handlers import deal_actions
from fixer.tg.handlers import deals_in_work as dw
from fixer.tg.handlers import items as items_panel
from fixer.tg.notifications import build_new_deal_text, new_deal_keyboard

from fixer_helpers import make_fixer

CREATED = "2026-09-22T07:28:36.123Z"


def _callbacks(markup):
    return [b.callback_data for row in markup.inline_keyboard for b in row]


def _rows(markup):
    return [[b.callback_data for b in row] for row in markup.inline_keyboard]


def _lot_item(item_id="it-1", name="ЧатГПТ PLUS"):
    return SimpleNamespace(id=item_id, name=name, created_at=CREATED, attachments=[SimpleNamespace(id="img")],
                           status=SimpleNamespace(name="APPROVED"), data_fields=[], comment="", price=100)


def _fixer(tmp_path, monkeypatch, *, ledger=False):
    """Склады «ЧатГПТ» (основной у it-1), «Бонус» и «Инструкция»; менеджер автовыдачи на файлах."""
    fixer = make_fixer()
    files = {}
    for name, content in (("ЧатГПТ", "MAIN-1\nMAIN-2\n"), ("Бонус", "BONUS-1\nBONUS-2\n"), ("Инструкция", "")):
        path = tmp_path / f"{name}.txt"
        path.write_text(content, encoding="utf-8")
        files[name] = path
    fixer.autodelivery_config = AutoDeliveryConfig(
        stocks={name: AutoDeliveryStock(file=str(path)) for name, path in files.items()},
        lots={"it-1": AutoDeliveryLot(stock="ЧатГПТ", name="ЧатГПТ PLUS", item_id="it-1", created_at=CREATED,
                                      image_id="img")})
    fixer.autodelivery_manager = AutoDeliveryManager(
        delivery_text_template="{item}", ledger_path=str(tmp_path / "l.db") if ledger else None)
    monkeypatch.setattr(stocks, "save", lambda fixer: stocks.apply(fixer))
    stocks.apply(fixer)
    return fixer, files


def _deal(deal_id="deal-1"):
    return SimpleNamespace(id=deal_id, item=_lot_item("copy-1"), user=SimpleNamespace(username="buyer"),
                           chat=SimpleNamespace(id="chat-1"), raw_status=SimpleNamespace(name="PAID"))


# ----------------------------------------------------------------------
# Конфиг
# ----------------------------------------------------------------------

def test_extra_stocks_drop_main_duplicates_and_unknown():
    config = AutoDeliveryConfig(
        stocks={"A": AutoDeliveryStock(file="a"), "B": AutoDeliveryStock(file="b")},
        lots={"x": AutoDeliveryLot(stock="A", extra_stocks=["B", "A", "B", "Пропал"])})
    assert config.lots["x"].extra_stocks == ["B"]
    assert [key for key, _ in config.extra_lots_of("B")] == ["x"]


def test_remove_stock_unbinds_main_and_drops_extra():
    config = AutoDeliveryConfig(
        stocks={"A": AutoDeliveryStock(file="a"), "B": AutoDeliveryStock(file="b")},
        lots={"x": AutoDeliveryLot(stock="A", extra_stocks=["B"]),
              "y": AutoDeliveryLot(stock="B", extra_stocks=["A"])})
    config.remove_stock("B")
    assert config.lots["x"].extra_stocks == [] and "y" not in config.lots and "B" not in config.stocks
    # Удаление основного: лот отвязывается целиком — бывший доп. сам выдавать не начнёт.
    config = AutoDeliveryConfig(
        stocks={"A": AutoDeliveryStock(file="a"), "B": AutoDeliveryStock(file="b")},
        lots={"x": AutoDeliveryLot(stock="A", extra_stocks=["B"])})
    config.remove_stock("A")
    assert config.lots == {}


# ----------------------------------------------------------------------
# Привязка и экраны
# ----------------------------------------------------------------------

def test_first_stock_is_main_next_is_extra(tmp_path, monkeypatch):
    fixer, _ = _fixer(tmp_path, monkeypatch)
    lot = _lot_item()
    assert ad.add_extra_stock(fixer, lot, "Бонус") is True
    assert ad.add_extra_stock(fixer, lot, "ЧатГПТ") is False  # уже основной
    binding = fixer.autodelivery_config.lots["it-1"]
    assert binding.stock == "ЧатГПТ" and binding.extra_stocks == ["Бонус"]
    # Сменить основной — доп. склады остаются (кроме ставшего основным).
    ad.bind_item(fixer, lot, "Инструкция")
    assert fixer.autodelivery_config.lots["it-1"].extra_stocks == ["Бонус"]
    ad.bind_item(fixer, lot, "Бонус")
    binding = fixer.autodelivery_config.lots["it-1"]
    assert binding.stock == "Бонус" and binding.extra_stocks == []
    # Лот без привязки: первый склад становится основным.
    fresh = _lot_item("it-2", "Другой")
    fresh.created_at = "2026-10-01T00:00:00.000Z"
    assert ad.add_extra_stock(fixer, fresh, "Бонус") is False
    assert fixer.autodelivery_config.lots["it-2"].stock == "Бонус"


def test_lot_view_shows_extra_stocks_with_remove_and_add(tmp_path, monkeypatch):
    fixer, _ = _fixer(tmp_path, monkeypatch)
    lot = _lot_item()
    ad.add_extra_stock(fixer, lot, "Бонус")
    text, markup = ad.build_lot_view(fixer, lot)
    assert "Склад 1 (ЧатГПТ) (2 шт.)" in text
    assert "Доп. склады" in text and "• Склад 2 (Бонус) (2 шт.)" in text
    rows = _rows(markup)
    assert rows[0] == ["ad:s:0"]
    assert rows[1] == ["ad:s:1", "adlxr:it-1:1"]
    assert rows[2] == ["adlx:it-1"]
    assert ["adlon:it-1", "adloff:it-1"] in rows
    # Выбор доп. склада: без основного и уже добавленных.
    text, markup = ad.build_choose_stock(fixer, lot, extra=True)
    assert "только вручную" in text
    assert [cb for cb in _callbacks(markup) if cb.startswith("adlxk:")] == ["adlxk:it-1:2"]
    assert "adlxnew:it-1" in _callbacks(markup)


def test_remove_extra_keeps_stock(tmp_path, monkeypatch):
    fixer, _ = _fixer(tmp_path, monkeypatch)
    lot = _lot_item()
    ad.add_extra_stock(fixer, lot, "Бонус")
    ad.remove_extra_stock(fixer, lot, "Бонус")
    assert fixer.autodelivery_config.lots["it-1"].extra_stocks == []
    assert "Бонус" in fixer.autodelivery_config.stocks


def test_add_lot_from_stock_page_adds_as_extra(tmp_path, monkeypatch):
    """«➕ Добавить лот» на складе: лот с основным складом получает этот склад как доп."""
    fixer, _ = _fixer(tmp_path, monkeypatch)
    lot = _lot_item()
    fixer.account.get_item = lambda id=None, slug=None: lot
    edits = []

    class Msg:
        async def edit_text(self, text, reply_markup=None, **k):
            edits.append(text)

    class Query:
        data = "ad:alp:1:it-1"
        message = Msg()

        async def answer(self, *a, **k):
            pass

    asyncio.run(ad.cb_add_lot_pick(Query(), fixer))
    binding = fixer.autodelivery_config.lots["it-1"]
    assert binding.stock == "ЧатГПТ" and binding.extra_stocks == ["Бонус"]
    assert edits[-1].startswith("➕ Склад добавлен как доп.")
    # Страница склада «Бонус»: лот — в блоке доп., кнопка ведёт на экран лота.
    text, markup = ad.build_stock_view(fixer, "Бонус")
    assert "Доп. склад для лотов (1)" in text and "adl:it-1:1" in _callbacks(markup)
    text, _ = ad.build_stocks_list(fixer)
    assert "➕ ЧатГПТ PLUS <i>(доп.)</i>" in text
    # В списке «Добавить лот» лот отмечен «➕».
    _, markup = ad.build_add_lot(fixer, "Бонус", [lot], 0)
    assert markup.inline_keyboard[0][0].text.startswith("➕ ")


# ----------------------------------------------------------------------
# Выдача с доп. склада
# ----------------------------------------------------------------------

def test_deliver_extra_takes_from_extra_stock_only(tmp_path, monkeypatch):
    fixer, files = _fixer(tmp_path, monkeypatch, ledger=True)
    ad.add_extra_stock(fixer, _lot_item(), "Бонус")
    deal = _deal()
    assert stocks.extra_stocks_for_deal(fixer, deal) == ["Бонус"]
    assert dw.deliver_extra(fixer, deal, "chat-1", "Бонус") == ("ok", None)
    assert fixer.account.sent_messages == [("chat-1", "BONUS-1")]
    assert files["Бонус"].read_text(encoding="utf-8") == "BONUS-2\n"
    assert files["ЧатГПТ"].read_text(encoding="utf-8") == "MAIN-1\nMAIN-2\n"
    # Журнал выдач не тронут: основная выдача по сделке по-прежнему возможна.
    assert fixer.autodelivery_manager.ledger.get_state("deal-1") is None
    # Склад, который не доп. у этого лота, — отказ.
    assert dw.deliver_extra(fixer, deal, "chat-1", "Инструкция") == ("none", None)


def test_deliver_extra_failure_returns_entry(tmp_path, monkeypatch):
    fixer, files = _fixer(tmp_path, monkeypatch)
    ad.add_extra_stock(fixer, _lot_item(), "Бонус")
    monkeypatch.setattr(dw, "send_delivery", lambda account, chat_id, text: ("failed", "boom"))
    assert dw.deliver_extra(fixer, _deal(), "chat-1", "Бонус") == ("failed", "boom")
    assert files["Бонус"].read_text(encoding="utf-8") == "BONUS-1\nBONUS-2\n"


def test_new_deal_keyboard_three_buttons_with_extra():
    l10n = make_fixer().l10n
    markup = new_deal_keyboard(l10n, "deal-1", extra=True)
    assert _rows(markup) == [["dl:ok:deal-1", "dl:min", "dl:x:deal-1"]]
    assert [b.text for b in markup.inline_keyboard[0]] == ["✅ Подтвердить", "➖ Свернуть", "📦 Выдать доп."]
    assert _rows(new_deal_keyboard(l10n, "deal-1")) == [["dl:ok:deal-1", "dl:min"]]
    assert markup.inline_keyboard[0][0].text != new_deal_keyboard(l10n, "deal-1").inline_keyboard[0][0].text


class _NotifMessage:
    """Уведомление «Новая сделка» с фото: подпись хранится как HTML."""

    def __init__(self, caption, reply_markup):
        self.photo = [object()]
        self.caption = caption
        self.text = None
        self.reply_markup = reply_markup
        self.edits = []

    @property
    def html_text(self):
        return self.caption

    async def edit_caption(self, caption=None, reply_markup=None, **_):
        self.caption, self.reply_markup = caption, reply_markup
        self.edits.append(caption)


class _Query:
    def __init__(self, data, message):
        self.data, self.message, self.alerts = data, message, []

    async def answer(self, text=None, show_alert=False, **_):
        if text:
            self.alerts.append(text)


def _notification(fixer, deal_id="deal-1", test=False):
    from fixer.tg.handlers.system import with_test_close

    text = build_new_deal_text(fixer.l10n, section="S", item="ЧатГПТ PLUS", buyer="buyer", price="100",
                               chat_id="chat-1", autodelivery=True)
    markup = new_deal_keyboard(fixer.l10n, deal_id, extra=True, test=test)
    if test:
        markup = with_test_close(fixer.l10n, markup)
    return text, _NotifMessage(text, markup)


def test_new_deal_extra_confirm_in_same_message_then_back(tmp_path, monkeypatch):
    fixer, files = _fixer(tmp_path, monkeypatch)
    lot = _lot_item()
    ad.add_extra_stock(fixer, lot, "Бонус")
    fixer.account.get_deal = lambda deal_id: _deal(deal_id)
    original, message = _notification(fixer)

    query = _Query("dl:x:deal-1", message)
    asyncio.run(deal_actions.cb_extra(query, fixer))
    assert message.caption.startswith(original)
    assert "Выдать с доп. склада?" in message.caption and "Склад 2 (Бонус) · 2 шт." in message.caption
    assert "\n\n━" not in message.caption
    assert _rows(message.reply_markup) == [["dl:xok:deal-1:1", "dl:xb:deal-1"]]

    asyncio.run(deal_actions.cb_extra_ok(_Query("dl:xok:deal-1:1", message), fixer))
    assert fixer.account.sent_messages == [("chat-1", "BONUS-1")]
    assert message.caption == original
    assert _rows(message.reply_markup) == [["dl:ok:deal-1", "dl:min", "dl:x:deal-1"]]

    # Каждый раз — через подтверждение; «Назад» возвращает уведомление без выдачи.
    asyncio.run(deal_actions.cb_extra(_Query("dl:x:deal-1", message), fixer))
    asyncio.run(deal_actions.cb_extra_back(_Query("dl:xb:deal-1", message), fixer))
    assert message.caption == original and len(fixer.account.sent_messages) == 1
    assert files["Бонус"].read_text(encoding="utf-8") == "BONUS-2\n"


def test_new_deal_several_extras_choose_first(tmp_path, monkeypatch):
    fixer, _ = _fixer(tmp_path, monkeypatch)
    lot = _lot_item()
    ad.add_extra_stock(fixer, lot, "Бонус")
    ad.add_extra_stock(fixer, lot, "Инструкция")
    fixer.account.get_deal = lambda deal_id: _deal(deal_id)
    _, message = _notification(fixer)
    asyncio.run(deal_actions.cb_extra(_Query("dl:x:deal-1", message), fixer))
    assert "выберите склад" in message.caption
    assert _rows(message.reply_markup) == [["dl:xs:deal-1:1"], ["dl:xs:deal-1:2"], ["dl:xb:deal-1"]]
    asyncio.run(deal_actions.cb_extra(_Query("dl:xs:deal-1:2", message), fixer))
    assert message.caption.count("Выдать с доп. склада") == 1 and "Склад 3 (Инструкция) · 0 шт." in message.caption
    query = _Query("dl:xok:deal-1:2", message)
    asyncio.run(deal_actions.cb_extra_ok(query, fixer))
    assert query.alerts == ["📦 Доп. склад «Инструкция» пуст."]
    assert fixer.account.sent_messages == []


def test_sample_new_deal_extra_keeps_close_and_sends_nothing(tmp_path, monkeypatch):
    fixer, _ = _fixer(tmp_path, monkeypatch)
    original, message = _notification(fixer, deal_id="test", test=True)
    assert _rows(message.reply_markup) == [["dl:test", "dl:min", "dl:x:test"], ["close"]]
    asyncio.run(deal_actions.cb_extra(_Query("dl:x:test", message), fixer))
    assert _rows(message.reply_markup) == [["dl:xok:test:0", "dl:xb:test"], ["close"]]
    query = _Query("dl:xok:test:0", message)
    asyncio.run(deal_actions.cb_extra_ok(query, fixer))
    assert "тестовое" in query.alerts[0] and fixer.account.sent_messages == []
    assert message.caption == original
    assert _rows(message.reply_markup) == [["dl:test", "dl:min", "dl:x:test"], ["close"]]


def test_deals_in_work_card_extra_button_and_confirm(tmp_path, monkeypatch):
    fixer, _ = _fixer(tmp_path, monkeypatch)
    l10n = fixer.l10n
    deal = _deal()
    _, markup = dw.build_card(l10n, deal, section="S", date="D", chat_id="chat-1", sent=False,
                              give_state="ready", extra=True)
    assert _rows(markup)[1] == ["dw:x:deal-1"]
    _, markup = dw.build_card(l10n, deal, section="S", date="D", chat_id="chat-1", sent=False, give_state="ready")
    assert "dw:x:deal-1" not in _callbacks(markup)
    ad.add_extra_stock(fixer, _lot_item(), "Бонус")
    text, markup = dw.build_extra_screen(fixer, deal, "Бонус", ["Бонус"])
    assert "Выдать с доп. склада?" in text and "buyer" in text
    assert _rows(markup) == [["dw:xok:deal-1:1", "dw:o:deal-1"]]
    text, markup = dw.build_extra_screen(fixer, deal, None, ["Бонус", "Инструкция"])
    assert _rows(markup) == [["dw:xs:deal-1:1"], ["dw:xs:deal-1:2"], ["dw:o:deal-1"]]


def test_item_card_autodelivery_and_site_in_one_row():
    from test_fixer_items import lot as make_lot

    l10n = make_fixer().l10n
    lot = make_lot(1)
    lot.slug = "lot-slug"
    _, markup = items_panel.build_item_card(l10n, lot, "выкл")
    row = [row for row in markup.inline_keyboard if any(b.callback_data == f"adl:{lot.id}" for b in row)][0]
    assert len(row) == 2 and row[1].url == "https://playerok.com/products/lot-slug"
