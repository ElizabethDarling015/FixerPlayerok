"""Маркер оплаты в чате без сделки (`deal: null`): не пустое событие, а сделка из чата или опрос."""
from types import SimpleNamespace

import pytest

from conftest import FakeAccount, drain_events, make_deal

from playerokapi.updater import events
from playerokapi.updater.runner import Runner


@pytest.fixture
def runner():
    return Runner(FakeAccount())


def paid(runner):
    return [e for e in drain_events(runner) if isinstance(e, events.ItemPaidEvent)]


def test_deal_taken_from_chat(runner):
    deal = make_deal("deal-7", chat_id="chat-7")
    full_chat = SimpleNamespace(id="chat-7", deals=[make_deal("old", status="CONFIRMED"), deal])
    runner.account.get_chat = lambda chat_id: full_chat
    runner._emit_item_paid(SimpleNamespace(id="chat-7"), None, None)
    emitted = paid(runner)
    assert len(emitted) == 1 and emitted[0].deal is deal


def test_no_deal_in_chat_leaves_payment_to_polling(runner):
    runner.account.get_chat = lambda chat_id: SimpleNamespace(id=chat_id, deals=[])
    runner._emit_item_paid(SimpleNamespace(id="chat-7"), None, None)
    assert paid(runner) == []
    # Опрос приносит ту же оплату со сделкой — событие одно, нормальное.
    runner._emit_item_paid(SimpleNamespace(id="chat-7"), None, make_deal("deal-7", chat_id="chat-7"))
    emitted = paid(runner)
    assert len(emitted) == 1 and emitted[0].deal.id == "deal-7"


def test_two_paid_deals_in_chat_are_not_guessed(runner):
    full_chat = SimpleNamespace(id="c", deals=[make_deal("a", chat_id="c"), make_deal("b", chat_id="c")])
    runner.account.get_chat = lambda chat_id: full_chat
    runner._emit_item_paid(SimpleNamespace(id="c"), None, None)
    assert paid(runner) == []


def test_already_handled_deal_is_skipped(runner):
    deal = make_deal("deal-7", chat_id="c")
    runner._emit_item_paid(deal.chat, None, deal)
    drain_events(runner)
    runner.account.get_chat = lambda chat_id: SimpleNamespace(id="c", deals=[deal])
    runner._emit_item_paid(SimpleNamespace(id="c"), None, None)
    assert paid(runner) == []


def test_chat_request_failure_is_quiet(runner):
    def boom(chat_id):
        raise RuntimeError("404")
    runner.account.get_chat = boom
    runner._emit_item_paid(SimpleNamespace(id="c"), None, None)
    runner._emit_item_paid(None, None, None)
    assert paid(runner) == []
