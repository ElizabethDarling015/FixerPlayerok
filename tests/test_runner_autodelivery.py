"""Тесты авто-выдачи через Runner: одна выдача на сделку, restore при сбое, direction, рестарт."""
import logging
from types import SimpleNamespace

import pytest

from conftest import FakeAccount, drain_events, make_deal

from playerokapi.autodelivery import AutoDeliveryManager
from playerokapi.common.enums import ItemDealDirections
from playerokapi.updater import events
from playerokapi.updater.runner import Runner


@pytest.fixture
def env(tmp_path):
    stock = tmp_path / "stock.txt"
    stock.write_text("SECRET-1\nSECRET-2\n", encoding="utf-8")
    manager = AutoDeliveryManager(
        config={"Лот": str(stock)},
        ledger_path=str(tmp_path / "ledger.sqlite3"),
    )
    account = FakeAccount()
    runner = Runner(account, autodelivery_manager=manager)
    runner.delivery_verify_delays = (0, 0)
    return SimpleNamespace(stock=stock, manager=manager, account=account, runner=runner,
                           tmp_path=tmp_path)


def paid_event(runner, deal):
    return events.ItemPaidEvent(runner, deal.chat, None, deal)


def test_ws_and_poll_duplicate_leads_to_single_delivery(env):
    deal = make_deal(direction=ItemDealDirections.OUT)

    # Оплату замечают оба источника: WS-маркер и поллинг.
    env.runner._emit_item_paid(deal.chat, None, deal)
    env.runner._emit_item_paid(deal.chat, None, deal)
    emitted = [e for e in drain_events(env.runner) if isinstance(e, events.ItemPaidEvent)]
    assert len(emitted) == 1

    env.runner._handle_autodelivery(emitted[0])
    assert env.account.sent_messages == [("chat-1", env.manager.format_delivery_text("SECRET-1"))]
    assert env.stock.read_text(encoding="utf-8") == "SECRET-2\n"
    assert env.manager.ledger.get_state(deal.id) == "sent"

    # Даже если событие каким-то образом дошло второй раз — журнал не даст выдать повторно.
    env.runner._handle_autodelivery(paid_event(env.runner, deal))
    assert len(env.account.sent_messages) == 1


def _playerok_refused():
    from playerokapi.common.exceptions import RequestPlayerokError
    return RequestPlayerokError(SimpleNamespace(status_code=403, text="", url="x",
                                                json=lambda: {"errors": [{"message": "нет доступа"}]}))


def test_send_failure_restores_stock_and_marks_ledger(env):
    """Playerok ответил отказом — сообщение точно не создано, позиция возвращается на склад."""
    deal = make_deal(direction=ItemDealDirections.OUT)

    def failing_send(chat_id, text=None, **kwargs):
        raise _playerok_refused()

    env.account.send_message = failing_send
    env.runner._handle_autodelivery(paid_event(env.runner, deal))

    # Товар вернулся на склад (в начало файла), журнал зафиксировал restored.
    assert env.stock.read_text(encoding="utf-8") == "SECRET-1\nSECRET-2\n"
    assert env.manager.ledger.get_state(deal.id) == "restored"


def test_incoming_deal_is_not_delivered(env):
    deal = make_deal(direction=ItemDealDirections.IN)
    env.runner._handle_autodelivery(paid_event(env.runner, deal))

    assert env.account.sent_messages == []
    assert env.stock.read_text(encoding="utf-8") == "SECRET-1\nSECRET-2\n"


def test_restart_does_not_redeliver_seen_deal(env, tmp_path):
    deal = make_deal(direction=ItemDealDirections.OUT)
    emitted_event = None
    env.runner._emit_item_paid(deal.chat, None, deal)
    emitted_event = drain_events(env.runner)[0]
    env.runner._handle_autodelivery(emitted_event)
    assert len(env.account.sent_messages) == 1

    # "Перезапуск процесса": новые Runner/менеджер над тем же файлом журнала.
    manager2 = AutoDeliveryManager(
        config={"Лот": str(env.stock)},
        ledger_path=str(tmp_path / "ledger.sqlite3"),
    )
    account2 = FakeAccount()
    runner2 = Runner(account2, autodelivery_manager=manager2)

    # Та же оплата замечена снова (например, поллинг видит PAID-переход при старте).
    runner2._emit_item_paid(deal.chat, None, deal)
    assert drain_events(runner2) == []
    assert account2.sent_messages == []


def test_stuck_reserved_deal_logged_on_start(env, tmp_path, caplog):
    env.manager.ledger.mark_reserved("deal-stuck", "Лот")

    with caplog.at_level(logging.ERROR, logger="playerokapi.runner"):
        env.runner._warn_about_stuck_deliveries()

    assert "deal-stuck" in caplog.text
    # Авто-повтора выдачи нет.
    assert env.account.sent_messages == []


def test_delivery_log_does_not_leak_secret(env, caplog):
    deal = make_deal(direction=ItemDealDirections.OUT)
    with caplog.at_level(logging.DEBUG):
        env.runner._handle_autodelivery(paid_event(env.runner, deal))
    assert "SECRET-1" not in caplog.text


def test_polled_payment_without_chat_loads_full_deal(env):
    """Поллинг отдаёт сделку без чата: Runner дозапрашивает её, иначе автовыдаче некуда писать."""
    polled = make_deal(direction=ItemDealDirections.OUT)
    full_chat = polled.chat
    polled.chat = None
    env.account.get_deal = lambda deal_id: SimpleNamespace(**{**vars(polled), "chat": full_chat})
    env.runner._emit_item_paid(None, None, polled)
    (event,) = [e for e in drain_events(env.runner) if isinstance(e, events.ItemPaidEvent)]
    assert event.deal.chat is full_chat


def _fresh_deal_404(env, fail_times):
    """Сделка из поллинга без чата; `deal` первые `fail_times` раз отвечает 404."""
    polled = make_deal(direction=ItemDealDirections.OUT)
    full_chat = polled.chat
    polled.chat = None
    calls = []

    def get_deal(deal_id):
        calls.append(deal_id)
        if len(calls) <= fail_times:
            raise RuntimeError("Не удалось найти в базе данных запись с указанным айди")
        return SimpleNamespace(**{**vars(polled), "chat": full_chat})

    env.account.get_deal = get_deal
    env.runner.paid_chat_retry_delays = (0, 0, 0)
    return polled, full_chat, calls


def _join_retries(runner):
    for thread in runner._paid_retry_threads:
        thread.join(timeout=5)


def test_fresh_deal_404_retried_until_chat(env):
    """Свежая сделка: `deal` сначала 404 — Runner повторяет в фоне и выдаёт с чатом, один раз."""
    polled, full_chat, calls = _fresh_deal_404(env, fail_times=2)
    env.runner._emit_item_paid(None, None, polled)
    _join_retries(env.runner)
    paid = [e for e in drain_events(env.runner) if isinstance(e, events.ItemPaidEvent)]
    assert len(paid) == 1 and paid[0].deal.chat is full_chat
    assert len(calls) == 3


def test_fresh_deal_retry_stops_when_ws_delivers(env):
    """Пока идут повторы, оплату с чатом принёс WebSocket — повтор останавливается, событие одно."""
    polled, full_chat, calls = _fresh_deal_404(env, fail_times=99)
    env.runner.paid_chat_retry_delays = (0.2, 0.2)
    env.runner._emit_item_paid(None, None, polled)  # поллинг: 404, повтор в фоне
    ws_deal = SimpleNamespace(**{**vars(polled), "chat": full_chat})
    env.runner._emit_item_paid(full_chat, None, ws_deal)  # WebSocket — с чатом
    _join_retries(env.runner)
    paid = [e for e in drain_events(env.runner) if isinstance(e, events.ItemPaidEvent)]
    assert len(paid) == 1 and paid[0].chat is full_chat
    assert len(calls) == 1  # дальше повтор увидел, что оплата уже обработана


def test_fresh_deal_never_found_emits_without_chat(env):
    """Чат так и не нашёлся — одно событие без чата (автовыдача сообщит «Товар не выдан»)."""
    polled, _, calls = _fresh_deal_404(env, fail_times=99)
    env.runner._emit_item_paid(None, None, polled)
    _join_retries(env.runner)
    paid = [e for e in drain_events(env.runner) if isinstance(e, events.ItemPaidEvent)]
    assert len(paid) == 1 and paid[0].deal.chat is None and paid[0].chat is None
    assert len(calls) == 1 + 3


def _timeout_send(env, delivered: bool):
    """Отправка обрывается таймаутом; `delivered` — дошло ли сообщение на самом деле."""
    from playerokapi.common.exceptions import RequestSendingError

    def send(chat_id, text=None, **kwargs):
        if delivered:
            env.account.sent_messages.append((chat_id, text))
        raise RequestSendingError("https://playerok.com/graphql", "Operation timed out")

    env.account.send_message = send


def _chat_with(env, texts):
    env.account.get_chat_messages = lambda chat_id, count=15: SimpleNamespace(messages=[
        SimpleNamespace(text=t, user=SimpleNamespace(id=env.account.id)) for t in texts])


def test_timeout_but_message_in_chat_counts_as_sent(env):
    """Таймаут, но сообщение дошло (нашлось в чате) — выдано, на склад не возвращается."""
    deal = make_deal(direction=ItemDealDirections.OUT)
    _timeout_send(env, delivered=True)
    _chat_with(env, ["Здравствуйте", env.manager.format_delivery_text("SECRET-1")])
    env.runner._handle_autodelivery(paid_event(env.runner, deal))
    assert env.stock.read_text(encoding="utf-8") == "SECRET-2\n"
    assert env.manager.ledger.get_state(deal.id) == "sent"
    assert env.manager.results[deal.id] == ("sent", None)


def test_timeout_and_message_absent_restores(env):
    """Таймаут, чат проверен дважды — сообщения нет: точно не дошло, позиция на склад."""
    deal = make_deal(direction=ItemDealDirections.OUT)
    _timeout_send(env, delivered=False)
    _chat_with(env, ["Здравствуйте"])
    env.runner._handle_autodelivery(paid_event(env.runner, deal))
    assert env.stock.read_text(encoding="utf-8") == "SECRET-1\nSECRET-2\n"
    assert env.manager.ledger.get_state(deal.id) == "restored"


def test_timeout_and_chat_unreachable_keeps_position_for_deal(env):
    """Таймаут и чат не проверить — «под вопросом»: позиция НЕ возвращается на склад (могла уйти
    покупателю), закреплена за сделкой в журнале, повторной выдачи нет."""
    deal = make_deal(direction=ItemDealDirections.OUT)
    _timeout_send(env, delivered=True)

    def unreachable(chat_id, count=15):
        raise RuntimeError("502")

    env.account.get_chat_messages = unreachable
    env.runner._handle_autodelivery(paid_event(env.runner, deal))
    assert env.stock.read_text(encoding="utf-8") == "SECRET-2\n"  # SECRET-1 не уйдёт следующему
    record = env.manager.ledger.get_record(deal.id)
    assert record["state"] == "doubtful" and record["item"] == "SECRET-1"
    assert env.manager.results[deal.id][0] == "doubtful"
    sent = len(env.account.sent_messages)
    env.runner._handle_autodelivery(paid_event(env.runner, deal))  # событие пришло ещё раз
    assert len(env.account.sent_messages) == sent and env.stock.read_text(encoding="utf-8") == "SECRET-2\n"


def test_server_5xx_is_not_definite_failure():
    """502 от Playerok — запрос мог выполниться: не «точно не дошло»; 4xx и GraphQL-отказ — точно."""
    from playerokapi.autodelivery import send_definitely_failed
    from playerokapi.common.exceptions import RequestFailedError

    assert not send_definitely_failed(RequestFailedError(SimpleNamespace(status_code=502, text="", url="x")))
    assert send_definitely_failed(RequestFailedError(SimpleNamespace(status_code=400, text="", url="x")))
    assert send_definitely_failed(_playerok_refused())
    assert not send_definitely_failed(RuntimeError("что-то непонятное"))
