"""Тесты уведомлений Fixer (`fixer.tg.notifications.Notifier`) на фейковом боте."""
from types import SimpleNamespace

from fixer.tg.notifications import Notifier
from playerokapi.updater.events import ItemPaidEvent, NewDealEvent, NewMessageEvent, NewReviewEvent

from fixer_helpers import FakeTgBot, make_fixer, make_chat, make_chat_message


def make_notifier(admin_ids={1, 2}) -> tuple[Notifier, object, FakeTgBot]:
    fixer = make_fixer()
    bot = FakeTgBot()
    admins = SimpleNamespace(all_ids=set(admin_ids))
    return Notifier(fixer, bot, admins), fixer, bot


def make_deal(item_name="Лот", deal_id="deal-1"):
    return SimpleNamespace(
        id=deal_id,
        item=SimpleNamespace(name=item_name),
        user=SimpleNamespace(username="buyer"),
        raw_status=SimpleNamespace(name="PAID"),
    )


async def test_new_deal_sent_to_all_admins():
    notifier, fixer, bot = make_notifier()
    await notifier.on_event(NewDealEvent(None, make_deal()))
    assert len(bot.sent) == 2
    assert {chat_id for chat_id, _ in bot.sent} == {1, 2}
    assert "Лот" in bot.sent[0][1]


async def test_toggle_disables_notification():
    notifier, fixer, bot = make_notifier()
    fixer.settings.notifications.new_deal = False
    await notifier.on_event(NewDealEvent(None, make_deal()))
    assert bot.sent == []


async def test_new_message_disabled_by_default():
    notifier, fixer, bot = make_notifier()
    event = NewMessageEvent(None, make_chat("pk-chat"), make_chat_message("привет"))
    await notifier.on_event(event)
    assert bot.sent == []  # new_message по умолчанию выключен


async def test_new_message_fills_reply_map():
    notifier, fixer, bot = make_notifier(admin_ids={7})
    fixer.settings.notifications.new_message = True
    event = NewMessageEvent(None, make_chat("pk-chat"), make_chat_message("привет <b>жирный</b>"))

    await notifier.on_event(event)

    assert len(bot.sent) == 1
    chat_id, text = bot.sent[0]
    assert "&lt;b&gt;" in text  # HTML экранирован
    # Соответствие TG-сообщение → чат Playerok сохранено для ответа reply'ем.
    assert notifier.reply_map == {(7, 1): "pk-chat"}


async def test_own_messages_not_notified():
    notifier, fixer, bot = make_notifier()
    fixer.settings.notifications.new_message = True
    own = make_chat_message("моё", user_id=fixer.account.id)
    await notifier.on_event(NewMessageEvent(None, make_chat(), own))
    assert bot.sent == []


def _bind_stock(fixer, results, size=4):
    from fixer.settings import AutoDeliveryLot, AutoDeliveryStock
    fixer.autodelivery_config.stocks["Склад"] = AutoDeliveryStock(file="x.txt")
    fixer.autodelivery_config.lots["Лот"] = AutoDeliveryLot(stock="Склад", name="Лот")
    fixer.autodelivery_manager = SimpleNamespace(
        results=results, ledger=None, stock_paths={"Склад": "x.txt"}, get_stock_size=lambda name: size,
    )


async def test_item_paid_with_delivery_notification():
    notifier, fixer, bot = make_notifier(admin_ids={1})
    # Runner выдал товар («sent») — ждём «Новую сделку», затем «Товар выдан».
    _bind_stock(fixer, {"deal-1": ("sent", None)}, size=42)
    deal = make_deal()
    await notifier.on_event(ItemPaidEvent(None, make_chat(), None, deal))

    assert len(bot.sent) == 2
    assert "новая сделка" in bot.sent[0][1].lower()
    assert "42 шт." in bot.sent[1][1]


async def test_item_paid_without_delivery():
    notifier, fixer, bot = make_notifier(admin_ids={1})
    _bind_stock(fixer, {})
    await notifier.on_event(ItemPaidEvent(None, make_chat(), None, make_deal()))
    assert len(bot.sent) == 1  # только «оплачен», без «выдан»


async def test_new_review():
    notifier, fixer, bot = make_notifier(admin_ids={1})
    review = SimpleNamespace(rating=5, text="топ", creator=SimpleNamespace(username="ivan"))
    await notifier.on_event(NewReviewEvent(None, review))
    assert "5" in bot.sent[0][1] and "ivan" in bot.sent[0][1]


async def test_notify_started():
    notifier, fixer, bot = make_notifier(admin_ids={1})
    await notifier.notify_started()
    text = bot.sent[0][1]
    assert "seller" in text and "100" in text


async def test_notify_error_respects_toggle():
    notifier, fixer, bot = make_notifier(admin_ids={1})
    await notifier.notify_error("boom")
    assert len(bot.sent) == 1
    fixer.settings.notifications.errors = False
    await notifier.notify_error("boom2")
    assert len(bot.sent) == 1


async def test_send_failure_to_one_admin_does_not_break_others():
    notifier, fixer, bot = make_notifier(admin_ids={1, 2})

    original = bot.send_message

    async def flaky(chat_id, text, **kwargs):
        if chat_id == 1:
            raise RuntimeError("blocked")
        return await original(chat_id, text, **kwargs)

    bot.send_message = flaky
    await notifier.notify_error("boom")
    assert [chat_id for chat_id, _ in bot.sent] == [2]


async def test_raise_limit_notification_names_the_lot_only_for_lot_limit():
    notifier, fixer, bot = make_notifier(admin_ids={1})
    await notifier.notify_raise_limit(spent=13, limit=20, kind="all", until="00:00", item="Лот <a>")
    assert "Лимит автоподнятия исчерпан" in bot.sent[-1][1] and "Лот &lt;a&gt;" in bot.sent[-1][1]
    await notifier.notify_raise_limit(spent=13, limit=20, kind="all", until="00:00")
    assert "Лот:" not in bot.sent[-1][1] and "{scope}" not in bot.sent[-1][1]
