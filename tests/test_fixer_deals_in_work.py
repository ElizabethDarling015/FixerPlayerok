"""«⏳ Сделки в работе»: что попадает в раздел, порядок, число в меню, кнопки, выдача со склада."""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from fixer.deals_in_work import DealsInWork, is_in_work
from fixer.tg.handlers import deals_in_work as dw
from fixer.tg.handlers import last_deals
from fixer.tg.handlers.menu import build_main_menu
from fixer_helpers import make_fixer
from playerokapi.autodelivery import AutoDeliveryManager
from playerokapi.common.enums import EventTypes, ItemDealDirections


def deal(i, status="PAID", problem=False, direction=ItemDealDirections.OUT, name=None):
    return SimpleNamespace(
        id=f"d{i}", user=SimpleNamespace(username=f"buyer{i}"),
        item=SimpleNamespace(id=f"it{i}", name=name or f"Лот {i}", price=100 + i),
        raw_status=SimpleNamespace(name=status) if status else None, has_problem=problem,
        direction=direction, chat=SimpleNamespace(id=f"chat-{i}"),
        created_at="2026-10-20T00:14:00.000Z",
    )


def ids(tracker):
    return [d.id for d in tracker.deals()]


def event(kind, d):
    return SimpleNamespace(type=kind, deal=d)


# ----------------------------------------------------------------------
# Что попадает в раздел и в каком порядке
# ----------------------------------------------------------------------

def test_rules():
    assert is_in_work("PAID", False)
    assert is_in_work("SENT", True)  # спор после подтверждения
    assert not is_in_work("SENT", False)
    for final in ("CONFIRMED", "CONFIRMED_AUTOMATICALLY", "ROLLED_BACK"):
        assert not is_in_work(final, True)


def test_events_keep_order_of_appearance():
    t = DealsInWork(order_file=None)
    t.on_event(event(EventTypes.NEW_DEAL, deal(1)))
    t.on_event(event(EventTypes.ITEM_PAID, deal(2, status=None)))  # WS: статуса нет, но это оплата
    t.on_event(event(EventTypes.NEW_DEAL, deal(3)))
    assert ids(t) == ["d1", "d2", "d3"]
    # Спор по сделке, которая уже в разделе, — остаётся на месте.
    t.on_event(event(EventTypes.DEAL_HAS_PROBLEM, deal(1, problem=True)))
    assert ids(t) == ["d1", "d2", "d3"] and t.has_problem("d1")
    # Подтвердили выдачу на сайте — уходит.
    t.on_event(event(EventTypes.ITEM_SENT, deal(2, status="SENT")))
    assert ids(t) == ["d1", "d3"]
    # Спор открыт позже, по уже подтверждённой сделке, — встаёт в конец.
    t.on_event(event(EventTypes.DEAL_HAS_PROBLEM, deal(2, status="SENT", problem=True)))
    assert ids(t) == ["d1", "d3", "d2"]
    # Спор после подтверждения закрыт — уходит; возврат — уходит.
    t.on_event(event(EventTypes.DEAL_PROBLEM_RESOLVED, deal(2, status="SENT")))
    t.on_event(event(EventTypes.DEAL_ROLLED_BACK, deal(1, status="ROLLED_BACK", problem=True)))
    assert ids(t) == ["d3"] and t.count == 1


def test_purchases_and_other_events_ignored():
    t = DealsInWork(order_file=None)
    t.on_event(event(EventTypes.NEW_DEAL, deal(1, direction=ItemDealDirections.IN)))
    t.on_event(event(EventTypes.NEW_MESSAGE, deal(2)))
    assert t.count == 0


def test_mark_sent_removes_and_stale_paid_does_not_return():
    t = DealsInWork(order_file=None)
    t.observe(deal(1))
    t.observe(deal(2, problem=True))
    t.mark_sent("d1")
    t.mark_sent("d2")
    assert ids(t) == ["d2"] and t.is_sent("d2")  # спор — остаётся, но выдача уже подтверждена
    # Playerok ещё несколько секунд отдаёт старый PAID — сделка не возвращается.
    t.observe(deal(1))
    t.replace_all([deal(2, problem=True), deal(1)])
    assert ids(t) == ["d2"] and t.is_sent("d2")


def test_first_sync_oldest_first_then_new_at_the_end(tmp_path):
    order = tmp_path / "order.json"
    t = DealsInWork(order_file=str(order))
    # Сайт отдаёт сначала новые.
    t.replace_all([deal(3), deal(2, status="CONFIRMED"), deal(1), deal(0, status="SENT", problem=True)])
    assert ids(t) == ["d0", "d1", "d3"] and t.synced
    t.replace_all([deal(4), deal(3), deal(1), deal(0, status="SENT", problem=True)])
    assert ids(t) == ["d0", "d1", "d3", "d4"]
    # После перезапуска порядок берётся из файла.
    t.observe(deal(5, status="SENT", problem=True))
    t2 = DealsInWork(order_file=str(order))
    t2.replace_all([deal(5, status="SENT", problem=True), deal(4), deal(3), deal(1),
                    deal(0, status="SENT", problem=True)])
    assert ids(t2) == ["d0", "d1", "d3", "d4", "d5"]


def test_resync_reads_all_sales_pages():
    fixer = make_fixer()
    pages = {None: ([deal(2), deal(1)], "c1"), "c1": ([deal(0, status="CONFIRMED")], None)}
    asked = []

    def get_deals(count, after_cursor, direction):
        asked.append((after_cursor, direction))
        items, nxt = pages[after_cursor]
        return SimpleNamespace(deals=items, page_info=SimpleNamespace(has_next_page=nxt is not None, end_cursor=nxt))

    fixer.account.get_deals = get_deals
    t = DealsInWork(order_file=None)
    assert asyncio.run(t.resync(fixer))
    assert asked == [(None, ItemDealDirections.OUT), ("c1", ItemDealDirections.OUT)]
    assert ids(t) == ["d1", "d2"]


# ----------------------------------------------------------------------
# Меню, список, карточка
# ----------------------------------------------------------------------

def test_main_menu_first_row_and_counter():
    fixer = make_fixer()
    fixer.deals_in_work = DealsInWork(order_file=None)
    _, markup = build_main_menu(fixer)
    first = markup.inline_keyboard[0]
    assert [b.callback_data for b in first] == ["chats", "dw"]
    assert first[1].text == "⏳ Сделки в работе"
    fixer.deals_in_work.observe(deal(1))
    fixer.deals_in_work.observe(deal(2))
    _, markup = build_main_menu(fixer)
    assert markup.inline_keyboard[0][1].text == "⏳ Сделки в работе (2)"


def test_list_text_and_buttons():
    l10n = make_fixer().l10n
    deals = [deal(1), deal(2, problem=True, name="Очень длинное название лота, которое не влезет")]
    text, markup = dw.build_list(l10n, deals, 0, {"d1": "Gemini → Подписки"}, {"d1": "20.10.2026, 05:14"})
    assert "\n\n━" not in text  # нет пустой строки перед разделителем
    lines = text.splitlines()
    assert lines[0] == "⏳ <b>Сделки в работе: 2</b>" and lines[1].startswith("━")
    assert "1. <b>Лот 1</b>" in text and "📂 Gemini → Подписки" in text
    assert "🕒 20.10.2026, 05:14" in text and "· ⚠️ Спор" in text
    rows = [[b.callback_data for b in row] for row in markup.inline_keyboard]
    assert rows[0] == ["dw:o:d1"] and rows[1] == ["dw:o:d2"]
    assert markup.inline_keyboard[1][0].text.startswith("2. ⚠️ ") and markup.inline_keyboard[1][0].text.endswith("…")
    assert rows[-1] == ["menu"]


def test_empty_list():
    text, _ = dw.build_list(make_fixer().l10n, [], 0)
    assert "Всё подтверждено" in text


def test_card_rows():
    l10n = make_fixer().l10n
    text, markup = dw.build_card(l10n, deal(1), section="S", date="D", chat_id="chat-1",
                                 sent=False, give_state="none")
    assert "\n\n━" not in text and "🆔 <code>chat-1</code>" in text
    rows = [[b.callback_data for b in row] for row in markup.inline_keyboard]
    assert rows == [["dw:ok:d1", "dw:give:d1", "dw:rb:d1"], ["dw:back", "menu"]]
    assert [b.text for b in markup.inline_keyboard[0]] == ["✅ Подтвердить", "📦 Выдать", "↩️ Возврат"]
    # Спор после подтверждения: вместо «Подтвердить» — заглушка.
    _, markup = dw.build_card(l10n, deal(1, status="SENT", problem=True), section="S", date="D",
                              chat_id="c", sent=True, give_state="given")
    assert markup.inline_keyboard[0][0].callback_data == "dw:sent:d1"
    assert markup.inline_keyboard[0][1].text == "📦 Выдано"
    assert markup.inline_keyboard[0][0].text == "✅ Подтверждено"
    # Только что подтверждено — остаётся навигация.
    text, markup = dw.build_card(l10n, deal(1), section="S", date="D", chat_id="c", sent=True,
                                 give_state="none", done=True)
    assert text.startswith("✅ <b>Выдача подтверждена</b>")
    assert [[b.callback_data for b in row] for row in markup.inline_keyboard] == [["dw:back", "menu"]]


# ----------------------------------------------------------------------
# Кнопки (на фейках)
# ----------------------------------------------------------------------

class FakeMessage:
    def __init__(self):
        self.edits = []

    async def edit_text(self, text, reply_markup=None, **_):
        self.edits.append((text, reply_markup))


class FakeQuery:
    def __init__(self, data):
        self.data, self.message, self.from_user, self.answers = data, FakeMessage(), SimpleNamespace(id=1), []

    async def answer(self, text=None, show_alert=False):
        self.answers.append((text, show_alert))


@pytest.fixture
def fixer(monkeypatch, tmp_path):
    monkeypatch.setattr(last_deals, "DATES_FILE", str(tmp_path / "dates.json"))
    f = make_fixer()
    f.deals_in_work = DealsInWork(order_file=None)
    f.account.get_my_items = lambda status, count: SimpleNamespace(items=[])
    dw._extra.clear()  # найденные поиском сделки — между тестами не переносятся
    return f


def test_confirm_button_sends_sent_and_removes_deal(fixer):
    calls = []
    fixer.account.update_deal = lambda deal_id, status: calls.append((deal_id, status.name))
    fixer.deals_in_work.observe(deal(1))
    query = FakeQuery("dw:ok:d1")
    asyncio.run(dw.cb_confirm(query, fixer))
    assert calls == [("d1", "SENT")]
    assert fixer.deals_in_work.count == 0
    assert query.answers[-1] == ("✅ Выдача подтверждена.", True)
    assert query.message.edits[-1][0].startswith("✅ <b>Выдача подтверждена</b>")


def test_new_deal_button_also_updates_counter(fixer):
    from fixer.tg.handlers import deal_actions
    fixer.account.update_deal = lambda deal_id, status: None
    fixer.deals_in_work.observe(deal(1))
    query = FakeQuery("dl:ok:d1")
    query.message = None  # сворачивать нечего
    asyncio.run(deal_actions.cb_confirm(query, fixer))
    assert fixer.deals_in_work.count == 0


def test_give_stub_when_no_stock(fixer):
    fixer.deals_in_work.observe(deal(1))
    query = FakeQuery("dw:give:d1")
    asyncio.run(dw.cb_give(query, fixer))
    assert query.answers == [("📦 Автовыдача для этого лота не настроена.", True)]
    assert fixer.account.sent_messages == []


def _with_stock(fixer, tmp_path, stock="KEY-1\nKEY-2\n"):
    from fixer.settings import AutoDeliveryLot, AutoDeliveryStock
    path = tmp_path / "stock.txt"
    path.write_text(stock, encoding="utf-8")
    fixer.autodelivery_config.stocks["Лот 1"] = AutoDeliveryStock(file=str(path))
    fixer.autodelivery_config.lots["Лот 1"] = AutoDeliveryLot(stock="Лот 1", name="Лот 1")
    fixer.autodelivery_manager = AutoDeliveryManager(
        config={"Лот 1": str(path)}, delivery_text_template="Ваш товар: {item}",
        ledger_path=str(tmp_path / "ledger.db"),
    )
    return path


def test_give_from_stock_once_even_with_autodelivery_off(fixer, tmp_path):
    fixer.settings.modules.autodelivery = False
    path = _with_stock(fixer, tmp_path)
    fixer.deals_in_work.observe(deal(1))
    query = FakeQuery("dw:give:d1")
    asyncio.run(dw.cb_give(query, fixer))
    assert fixer.account.sent_messages == [("chat-1", "Ваш товар: KEY-1")]
    assert query.answers[0] == ("📦 Товар отправлен покупателю в чат сделки.", True)
    assert path.read_text(encoding="utf-8").strip() == "KEY-2"
    # Повторно — уже выдано, второй ключ не уходит; кнопка подписана «Товар выдан».
    query = FakeQuery("dw:give:d1")
    asyncio.run(dw.cb_give(query, fixer))
    assert query.answers == [("📦 Товар по этой сделке уже выдан.", True)]
    assert len(fixer.account.sent_messages) == 1
    # Выдачу не подтверждает: сделка в работе.
    assert fixer.deals_in_work.count == 1


def test_give_failure_returns_item_to_stock(fixer, tmp_path):
    """Playerok отказал — позиция точно не ушла и возвращается на склад."""
    from types import SimpleNamespace as _N

    from playerokapi.common.exceptions import RequestPlayerokError
    path = _with_stock(fixer, tmp_path, "KEY-1\n")

    def boom(chat_id, text=None, **_):
        raise RequestPlayerokError(_N(status_code=403, text="", url="x",
                                      json=lambda: {"errors": [{"message": "нет связи"}]}))

    fixer.account.send_message = boom
    fixer.deals_in_work.observe(deal(1))
    query = FakeQuery("dw:give:d1")
    asyncio.run(dw.cb_give(query, fixer))
    assert query.answers[0][0].startswith("❌ Товар не отправлен: нет связи")
    assert path.read_text(encoding="utf-8").strip() == "KEY-1"
    assert dw.give_state(fixer, deal(1)) == "ready"


def test_empty_stock_stub(fixer, tmp_path):
    _with_stock(fixer, tmp_path, "")
    fixer.deals_in_work.observe(deal(1))
    query = FakeQuery("dw:give:d1")
    asyncio.run(dw.cb_give(query, fixer))
    assert query.answers == [("📦 Склад этого лота пуст.", True)]


def test_gone_deal_shows_list(fixer):
    query = FakeQuery("dw:o:d9")
    asyncio.run(dw.cb_open(query, fixer))
    assert query.answers[0] == ("Этой сделки уже нет в работе.", True)
    assert query.message.edits and "Сделки в работе: 0" in query.message.edits[-1][0]


def test_refund_asks_first_then_rolls_back(fixer):
    calls = []
    fixer.account.update_deal = lambda deal_id, status: calls.append((deal_id, status.name))
    fixer.deals_in_work.observe(deal(1))
    query = FakeQuery("dw:rb:d1")
    asyncio.run(dw.cb_refund(query, fixer))
    text, markup = query.message.edits[-1]
    assert calls == [] and "Вернуть деньги покупателю?" in text and "101 ₽" in text and "\n\n━" not in text
    assert [b.callback_data for b in markup.inline_keyboard[0]] == ["dw:rbok:d1", "dw:o:d1"]

    query = FakeQuery("dw:rbok:d1")
    asyncio.run(dw.cb_refund_ok(query, fixer))
    assert calls == [("d1", "ROLLED_BACK")]
    assert fixer.deals_in_work.count == 0
    text, markup = query.message.edits[-1]
    assert text.startswith("↩️ <b>Деньги возвращены</b>")
    assert [[b.callback_data for b in row] for row in markup.inline_keyboard] == [["dw:back", "menu"]]
    # Playerok ещё отдаёт старый PAID — сделка не возвращается в раздел.
    fixer.deals_in_work.observe(deal(1))
    assert fixer.deals_in_work.count == 0


def test_refund_refused_shows_error_in_same_message(fixer):
    def refuse(deal_id, status):
        raise RuntimeError("FORBIDDEN")

    fixer.account.update_deal = refuse
    fixer.deals_in_work.observe(deal(1))
    query = FakeQuery("dw:rbok:d1")
    asyncio.run(dw.cb_refund_ok(query, fixer))
    text, markup = query.message.edits[-1]
    assert text.startswith("⚠️ Playerok не оформил возврат: FORBIDDEN")
    assert fixer.deals_in_work.count == 1


# ----------------------------------------------------------------------
# Споры сверху, поиск по ID, карточка из уведомления о споре
# ----------------------------------------------------------------------

def test_disputes_listed_first_in_order_of_appearance():
    t = DealsInWork(order_file=None)
    for d in (deal(1), deal(2, problem=True), deal(3), deal(4, status="SENT", problem=True)):
        t.observe(d)
    assert [d.id for d in t.listed()] == ["d2", "d4", "d1", "d3"]
    assert ids(t) == ["d1", "d2", "d3", "d4"]  # сам порядок появления не меняется


def test_list_has_find_button(fixer):
    fixer.deals_in_work.observe(deal(1))
    _, markup = dw.build_list(fixer.l10n, fixer.deals_in_work.listed(), 0)
    assert ["dw:r:0", "dw:find"] in [[b.callback_data for b in row] for row in markup.inline_keyboard]


class PanelBot:
    def __init__(self):
        self.edits = []

    async def edit_message_text(self, text, chat_id, message_id, reply_markup=None):
        self.edits.append((text, reply_markup))


class UserMessage:
    def __init__(self, text, bot):
        self.text, self.bot, self.reply_to_message, self.deleted = text, bot, None, False

    async def delete(self):
        self.deleted = True

    async def answer(self, text, reply_markup=None):
        raise AssertionError("бот прислал новое сообщение: " + text)


def _search_state():
    from aiogram.fsm.context import FSMContext
    from aiogram.fsm.storage.base import StorageKey
    from aiogram.fsm.storage.memory import MemoryStorage
    return FSMContext(MemoryStorage(), StorageKey(bot_id=1, chat_id=1, user_id=1))


def _search(fixer, text):
    bot, state = PanelBot(), _search_state()
    query = FakeQuery("dw:find")
    query.message.chat, query.message.message_id = SimpleNamespace(id=1), 7
    asyncio.run(dw.cb_find(query, fixer, state))
    message = UserMessage(text, bot)
    asyncio.run(dw.on_find_id(message, state, fixer))
    return bot, message, state


UID = "1f1d6faf-6864-6a00-726e-34195bd780d6"


def test_find_by_deal_id_and_chat_id_opens_card_in_same_message(fixer):
    d = deal(1)
    d.id = UID
    fixer.deals_in_work.observe(d)
    bot, message, state = _search(fixer, f"  {UID.upper()} ")
    assert message.deleted and "⏳ <b>Сделка в работе</b>" in bot.edits[-1][0]
    assert asyncio.run(state.get_state()) is None
    bot, _, _ = _search(fixer, "чат chat-1")  # ID чата — не UUID: подсказка с ошибкой
    assert bot.edits[-1][0].startswith("⚠️ Не вижу ID")


def test_find_loads_deal_outside_section_and_refund_works(fixer):
    calls = []
    outside = deal(5, status="SENT")
    outside.id = UID
    fixer.account.get_deal = lambda deal_id: outside if deal_id == UID else None
    fixer.account.update_deal = lambda deal_id, status: calls.append((deal_id, status.name))
    bot, _, _ = _search(fixer, UID)
    text, markup = bot.edits[-1]
    assert "Сделка в работе" in text
    assert [b.callback_data for b in markup.inline_keyboard[0]] == [f"dw:sent:{UID}", f"dw:give:{UID}", f"dw:rb:{UID}"]
    query = FakeQuery(f"dw:rbok:{UID}")
    asyncio.run(dw.cb_refund_ok(query, fixer))
    assert calls == [(UID, "ROLLED_BACK")]
    # Завершённая сделка — только навигация.
    outside.raw_status = SimpleNamespace(name="CONFIRMED")
    dw._extra.clear()
    bot, _, _ = _search(fixer, UID)
    text, markup = bot.edits[-1]
    assert text.startswith("🤝 <b>Сделка завершена</b>")
    assert [[b.callback_data for b in row] for row in markup.inline_keyboard] == [["dw:back", "menu"]]


def test_find_not_found_and_purchase(fixer):
    fixer.account.get_deal = lambda deal_id: None
    bot, _, state = _search(fixer, UID)
    assert bot.edits[-1][0].startswith("⚠️ Сделка с таким ID не найдена.")
    assert asyncio.run(state.get_state()) is not None  # ждём следующий ID
    mine = deal(6, direction=ItemDealDirections.IN)
    fixer.account.get_deal = lambda deal_id: mine
    dw._extra.clear()
    bot, _, _ = _search(fixer, UID)
    assert bot.edits[-1][0].startswith("⚠️ Это ваша покупка")


def test_dispute_notification_has_card_and_close_in_one_row(fixer):
    from playerokapi.common.enums import EventTypes
    from fixer.tg.notifications import Notifier

    class Bot:
        def __init__(self):
            self.sent = []

        async def send_message(self, chat_id, text, reply_markup=None, **_):
            self.sent.append((text, reply_markup))
            return SimpleNamespace(chat=SimpleNamespace(id=chat_id), message_id=1)

    bot = Bot()
    notifier = Notifier(fixer, bot, SimpleNamespace(all_ids={1}))
    d = deal(1, problem=True)
    d.item.game = SimpleNamespace(name="Gemini")
    asyncio.run(notifier.on_event(SimpleNamespace(type=EventTypes.DEAL_HAS_PROBLEM, deal=d)))
    text, markup = bot.sent[-1]
    assert "Проблема в сделке" in text
    assert [[(b.text, b.callback_data) for b in row] for row in markup.inline_keyboard] == [
        [("📋 Карточка сделки", "dw:n:d1"), ("❌ Закрыть", "close")]]
    fixer.deals_in_work.observe(d)
    query = FakeQuery("dw:n:d1")
    asyncio.run(dw.cb_from_notification(query, fixer))
    assert "⚠️ <b>Открыт спор</b>" in query.message.edits[-1][0]


def test_give_no_answer_keeps_item_for_deal(fixer, tmp_path, monkeypatch):
    """Ручная выдача: Playerok не ответил и чат не проверить — позиция закреплена за сделкой,
    на склад не возвращается, повторно «📦 Выдать» не выдаёт."""
    import playerokapi.autodelivery as ad

    monkeypatch.setattr(ad, "DELIVERY_VERIFY_DELAYS", (0, 0))
    path = _with_stock(fixer, tmp_path, "KEY-1\nKEY-2\n")

    def timeout(chat_id, text=None, **_):
        raise RuntimeError("Operation timed out")

    def unreachable(chat_id, count=15):
        raise RuntimeError("502")

    fixer.account.send_message = timeout
    fixer.account.get_chat_messages = unreachable
    fixer.deals_in_work.observe(deal(1))
    query = FakeQuery("dw:give:d1")
    asyncio.run(dw.cb_give(query, fixer))
    assert query.answers[0][0].startswith("⚠️ Playerok не ответил")
    assert path.read_text(encoding="utf-8") == "KEY-2\n"
    record = fixer.autodelivery_manager.ledger.get_record("d1")
    assert record["state"] == "doubtful" and record["item"] == "KEY-1"
    assert dw.give_state(fixer, deal(1)) == "given"


def _doubtful_deal(fixer, tmp_path):
    """Сделка «под вопросом»: KEY-1 снят со склада и закреплён за d1."""
    path = _with_stock(fixer, tmp_path, "KEY-2\n")
    ledger = fixer.autodelivery_manager.ledger
    ledger.mark_reserved("d1", "Лот 1", None, "KEY-1")
    ledger.mark_doubtful("d1")
    fixer.playerok_connected = True
    fixer.account.get_deal = lambda deal_id: SimpleNamespace(id=deal_id, chat=SimpleNamespace(id="chat-1"))
    return path, ledger


def _notif_query(data):
    query = FakeQuery(data)
    query.message.text = query.message.html_text = "⚠️ <b>Выдача под вопросом</b>\n━━━━━━━━━━━━━━━━━━━\nкнопки"
    query.message.caption = None
    return query


def test_doubtful_resend_sends_same_item(fixer, tmp_path):
    """«🔁 Отправить ещё раз» — та же позиция KEY-1 (не новая со склада), выдача завершена."""
    from fixer.tg.handlers import autodelivery as ad_panel

    path, ledger = _doubtful_deal(fixer, tmp_path)
    sent = []
    fixer.account.send_message = lambda chat_id, text=None, **_: sent.append((chat_id, text))
    query = _notif_query("adn:resend:d1")
    asyncio.run(ad_panel.cb_notify_resend(query, fixer))
    assert sent == [("chat-1", "Ваш товар: KEY-1")]
    assert path.read_text(encoding="utf-8") == "KEY-2\n"
    assert ledger.get_state("d1") == "sent"
    assert query.message.edits[-1][0].endswith("✅ Позиция отправлена покупателю ещё раз.")
    # Повторное нажатие — выдача уже завершена, второй раз не отправляется.
    query = _notif_query("adn:resend:d1")
    asyncio.run(ad_panel.cb_notify_resend(query, fixer))
    assert len(sent) == 1 and "уже завершена" in query.answers[0][0]


def test_doubtful_restore_returns_item_to_stock_front(fixer, tmp_path):
    """«↩️ Вернуть на склад» — KEY-1 возвращается в начало склада, один раз."""
    from fixer.tg.handlers import autodelivery as ad_panel

    path, ledger = _doubtful_deal(fixer, tmp_path)
    query = _notif_query("adn:restore:d1")
    asyncio.run(ad_panel.cb_notify_restore(query, fixer))
    assert path.read_text(encoding="utf-8") == "KEY-1\nKEY-2\n"
    assert ledger.get_state("d1") == "restored"
    query = _notif_query("adn:restore:d1")
    asyncio.run(ad_panel.cb_notify_restore(query, fixer))
    assert path.read_text(encoding="utf-8") == "KEY-1\nKEY-2\n"  # не задвоилось


def test_doubtful_notification_buttons(fixer, tmp_path):
    """Уведомление «Выдача под вопросом»: причина и три кнопки по сделке."""
    from fixer.tg.notifications import Notifier

    _doubtful_deal(fixer, tmp_path)
    sent = []

    class Bot:
        async def send_message(self, chat_id, text, reply_markup=None, **_):
            sent.append((text, reply_markup))
            return SimpleNamespace(message_id=1, chat=SimpleNamespace(id=chat_id))

    fixer.account.get_deal = lambda deal_id: None
    notifier = Notifier(fixer, Bot(), SimpleNamespace(all_ids={1}))
    asyncio.run(notifier.notify_delivery_interrupted("d1", "Лот 1", error="Operation timed out"))
    text, markup = sent[0]
    assert "Выдача под вопросом" in text and "Operation timed out" in text
    assert [b.callback_data for row in markup.inline_keyboard for b in row] == [
        "adn:done:d1", "adn:resend:d1", "adn:restore:d1"]
