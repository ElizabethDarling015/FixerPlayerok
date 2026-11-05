"""Пополнение баланса: подробности шлюза, статус зачисления, путь в Telegram на моках."""
from __future__ import annotations

import asyncio
import datetime
from types import SimpleNamespace

from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from fixer.topup import Payment, deposit_status, gateway_details
from fixer.tg.handlers import topup as tp

from fixer_helpers import make_fixer

#: Ответ шлюза Tome — как в HAR пополнения на 100 ₽ (телефон и IP убраны).
TOME = {
    "confirmation": {
        "return_url": "https://playerok.com/transaction/1f1d8e60-f679-63c0-eddb-05e721a1dedb",
        "confirmation_url": "https://payment.tome.ge/01m6n7xqxraq2ejte2gtd4fkk7/receipt",
        "submit_url": "https://qr.nspk.ru/BD10104O7UL07G7G9CKRLM1T6NP9RV3G",
        "type": "redirect",
    },
    "id": "01m6n7xqxraq2ejte2gtd4fkk7",
    "amount": {"value": "102.00", "currency": "RUB"},
    "metadata": {"orderId": "1f1d8e60-f679-63c0-eddb-05e721a1dedb"},
    "status": "pending",
}
PAGE = "https://payment.tome.ge/01m6n7xqxraq2ejte2gtd4fkk7/receipt"


def test_gateway_details_from_tome():
    asked = []
    payment = gateway_details(Payment(100, "SBP", "СБП", PAGE), fetch=lambda url: asked.append(url) or TOME)
    assert asked == ["https://payment.tome.ge/api/payments/01m6n7xqxraq2ejte2gtd4fkk7"]
    assert payment.bank_url == "https://qr.nspk.ru/BD10104O7UL07G7G9CKRLM1T6NP9RV3G"
    assert payment.to_pay == 102.0 and payment.transaction_id == "1f1d8e60-f679-63c0-eddb-05e721a1dedb"


def test_other_gateway_or_error_keeps_plain_link():
    other = gateway_details(Payment(100, "SBP", "СБП", "https://pay.other.com/x"),
                            fetch=lambda url: (_ for _ in ()).throw(AssertionError("не должен ходить")))
    assert other.bank_url is None and other.url == "https://pay.other.com/x"

    def broken(url):
        raise TimeoutError("нет связи")

    assert gateway_details(Payment(100, "SBP", "СБП", PAGE), fetch=broken).bank_url is None
    bad = dict(TOME, confirmation={**TOME["confirmation"], "submit_url": "https://evil.example/x"})
    assert gateway_details(Payment(100, "SBP", "СБП", PAGE), fetch=lambda url: bad).bank_url is None


def test_deposit_status_by_id_and_by_list():
    status = lambda name: SimpleNamespace(name=name)  # noqa: E731
    account = SimpleNamespace(get_transaction=lambda tx_id: SimpleNamespace(status=status("CONFIRMED")))
    assert deposit_status(account, Payment(100, "SBP", "СБП", PAGE, transaction_id="tx")) == "CONFIRMED"

    now = datetime.datetime.now(datetime.timezone.utc)
    old = SimpleNamespace(id="old", value=100, status=status("CONFIRMED"),
                          created_at=(now - datetime.timedelta(hours=1)).isoformat())
    new = SimpleNamespace(id="new", value=100, status=status("PENDING"), created_at=now.isoformat())
    account = SimpleNamespace(get_transactions=lambda *a: SimpleNamespace(transactions=[old, new]))
    payment = Payment(100, "SBP", "СБП", "https://pay.other.com/x")
    assert deposit_status(account, payment) == "PENDING" and payment.transaction_id == "new"


class PanelBot:
    def __init__(self):
        self.edits, self.sent = [], []

    async def edit_message_text(self, text, chat_id, message_id, reply_markup=None):
        self.edits.append((text, reply_markup))

    async def send_message(self, chat_id, text, reply_markup=None):
        self.sent.append(text)


class Panel:
    def __init__(self, bot):
        self.bot, self.chat, self.message_id, self.edits = bot, SimpleNamespace(id=1), 7, []

    async def edit_text(self, text, reply_markup=None):
        self.edits.append((text, reply_markup))


class Query:
    def __init__(self, data, message):
        self.data, self.message, self.from_user, self.alerts = data, message, SimpleNamespace(id=5), []

    async def answer(self, text=None, show_alert=False):
        self.alerts.append(text)


class UserMessage:
    def __init__(self, text, bot):
        self.text, self.bot, self.reply_to_message, self.deleted = text, bot, None, False
        self.from_user, self.chat = SimpleNamespace(id=5), SimpleNamespace(id=1)

    async def delete(self):
        self.deleted = True

    async def answer(self, text, reply_markup=None):
        raise AssertionError("новое сообщение: " + text)


def _buttons(markup):
    return [(b.text, b.callback_data or b.url) for row in markup.inline_keyboard for b in row]


def test_topup_flow_in_one_message(monkeypatch):
    monkeypatch.setattr(tp, "_start_tracker", lambda *a: None)
    monkeypatch.setattr(tp, "gateway_details", lambda payment: gateway_details(payment, fetch=lambda url: TOME))
    fixer = make_fixer()
    sbp = SimpleNamespace(id="SBP", name="СБП", min_in=9, max_in=100000, payment_methods=[])
    fixer.account.get_deposit_providers = lambda: [sbp]
    created = []
    fixer.account.create_payment_url = lambda value, provider, method=None: created.append((value, provider)) or PAGE
    bot = PanelBot()
    panel = Panel(bot)
    state = FSMContext(MemoryStorage(), StorageKey(bot_id=1, chat_id=1, user_id=5))

    asyncio.run(tp.cb_methods(Query("tp", panel), fixer, state))
    text, markup = panel.edits[-1]
    assert "Пополнение баланса" in text and "СБП" in text and ("СБП", "tp:m:SBP") in _buttons(markup)
    asyncio.run(tp.cb_method(Query("tp:m:SBP", panel), fixer, state))
    assert "Сколько зачислить" in panel.edits[-1][0]

    asyncio.run(tp.on_amount(UserMessage("5", bot), state, fixer))
    assert bot.edits[-1][0].startswith("⚠️ Меньше минимальной") and created == []

    typed = UserMessage("100", bot)
    asyncio.run(tp.on_amount(typed, state, fixer))
    assert typed.deleted and created == [(100, "SBP")]
    text, markup = bot.edits[-1]
    assert "Пополнение на 100 ₽" in text and "К оплате с комиссией: <b>102 ₽</b>" in text
    buttons = _buttons(markup)
    assert ("🏦 Оплатить в приложении банка", TOME["confirmation"]["submit_url"]) in buttons
    assert ("🔗 Страница оплаты", PAGE) in buttons and ("🔄 Проверить оплату", "tp:chk") in buttons

    fixer.account.get_transaction = lambda tx_id: SimpleNamespace(status=SimpleNamespace(name="PENDING"))
    q = Query("tp:chk", panel)
    asyncio.run(tp.cb_check(q, fixer))
    assert q.alerts[-1].startswith("Оплата пока не поступила")
    fixer.account.get_transaction = lambda tx_id: SimpleNamespace(status=SimpleNamespace(name="CONFIRMED"))
    fixer.account.get_balance = lambda: None
    asyncio.run(tp.cb_check(Query("tp:chk", panel), fixer))
    assert panel.edits[-1][0].startswith("✅ <b>Баланс пополнен на 100 ₽</b>")


def test_tracker_sends_separate_notification(monkeypatch):
    monkeypatch.setattr(tp, "TRACK_EVERY", 0)
    fixer = make_fixer()
    fixer.account.get_balance = lambda: None
    fixer.account.get_transaction = lambda tx_id: SimpleNamespace(status=SimpleNamespace(name="CONFIRMED"))
    payment = Payment(100, "SBP", "СБП", PAGE, transaction_id="tx")
    tp._payments[5] = payment
    bot = PanelBot()
    asyncio.run(tp._track(fixer, bot, 1, 5, payment))
    assert bot.sent and bot.sent[0].startswith("✅ <b>Баланс пополнен на 100 ₽</b>") and 5 not in tp._payments
