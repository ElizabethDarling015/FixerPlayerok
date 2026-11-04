"""Напоминание за сутки до снятия лота, экран из фото-уведомления, версии на экране обновления."""
from __future__ import annotations

import asyncio
import datetime
from types import SimpleNamespace

import pytest

from fixer.modules import showcase as showcase_module
from fixer.modules.showcase import ShowcaseModule
from fixer.self_update import VersionInfo
from fixer.tg.handlers.common import safe_edit
from fixer.tg.handlers.system import update_versions_text
from fixer.tg.notifications import Notifier
from playerokapi.common.enums import ItemStatuses

from fixer_helpers import make_fixer

NOW = datetime.datetime(2026, 11, 4, 10, 0, tzinfo=datetime.timezone.utc)


def lot(item_id, hours_left):
    until = (NOW + datetime.timedelta(hours=hours_left)).isoformat().replace("+00:00", "Z")
    return SimpleNamespace(id=item_id, name=f"Лот {item_id}", price=299, status=ItemStatuses.APPROVED,
                           status_expiration_date=until, attachment=None, game=None, category=None)


class RecordingNotifier:
    def __init__(self):
        self.sent = []

    async def notify_item_expiring_soon(self, item, until, left):
        self.sent.append((item.id, until, left))


@pytest.fixture
def module(tmp_path, monkeypatch):
    monkeypatch.setattr(showcase_module, "EXPIRING_WARNED_FILE", str(tmp_path / "warned.json"))
    fixer = make_fixer()
    fixer.notifier = RecordingNotifier()
    items = {it.id: it for it in [lot("a", 23), lot("b", 2.25), lot("c", 30), lot("e", 60), lot("d", -1)]}
    fixer.account.get_my_items = lambda status, count, cursor: SimpleNamespace(
        items=[it for it in items.values() if it.status in status], page_info=None)
    fixer.account.get_item = lambda item_id: items.get(item_id)
    timers = []
    fixer.spawn = lambda coro: (timers.append(coro), coro.close())
    mod = ShowcaseModule(fixer)
    delays = []
    original = mod._remind_later

    def remember(item_id, until_iso, delay):
        delays.append((item_id, round(delay / 3600, 2)))
        return original(item_id, until_iso, delay)

    mod._remind_later = remember
    return mod, fixer, items, delays


def test_daily_scan_sets_alarm_a_day_before(module):
    mod, fixer, items, delays = module
    planned = asyncio.run(mod.check_expiring(NOW))
    # «c» снимут через 30 ч — будильник через 6 ч; «e» (60 ч) — на следующем просмотре.
    assert [it.id for it in planned] == ["a", "b", "c"]
    assert delays == [("a", 0.0), ("b", 0.0), ("c", 6.0)]
    # Тот же просмотр ещё раз — будильники не дублируются.
    assert asyncio.run(mod.check_expiring(NOW)) == []


def test_alarm_checks_lot_once_and_sends_once(module):
    mod, fixer, items, _ = module
    a = items["a"]
    assert asyncio.run(mod.remind("a", a.status_expiration_date, NOW)) is True
    assert fixer.notifier.sent == [("a", fixer.notifier.sent[0][1], "23 ч")]
    assert asyncio.run(mod.remind("a", a.status_expiration_date, NOW)) is False  # один раз на срок
    b = items["b"]
    assert asyncio.run(mod.remind("b", b.status_expiration_date, NOW)) is True
    assert fixer.notifier.sent[-1][2] == "2 ч 15 мин"
    # Лот подняли (срок новый) — старый будильник ничего не шлёт.
    c = items["c"]
    old = c.status_expiration_date
    c.status_expiration_date = (NOW + datetime.timedelta(days=30)).isoformat()
    assert asyncio.run(mod.remind("c", old, NOW + datetime.timedelta(hours=6))) is False
    assert len(fixer.notifier.sent) == 2


def test_reminder_notification_looks_like_playerok_and_has_buttons():
    fixer = make_fixer()

    class Bot:
        def __init__(self):
            self.sent = []

        async def send_message(self, chat_id, text, reply_markup=None, **_):
            self.sent.append((text, reply_markup))
            return SimpleNamespace(chat=SimpleNamespace(id=chat_id), message_id=1)

    bot = Bot()
    notifier = Notifier(fixer, bot, SimpleNamespace(all_ids={1}))
    notifier._resolve_item_image = lambda item: asyncio.sleep(0, result=None)
    asyncio.run(notifier.notify_item_expiring_soon(lot("a", 23), "05.11.2026 в 09:00", "23 ч"))
    text, markup = bot.sent[-1]
    assert text.startswith("⏳ <b>Лот скоро снимут с продажи</b>")
    assert "💰 <b>Цена:</b> 299 ₽" in text and "через 23 ч" in text and "Обновите премиум" in text
    assert [[(b.text, b.callback_data) for b in row] for row in markup.inline_keyboard] == [
        [("⬆️ Обновить премиум", "it:up:a"), ("❌ Закрыть", "close")]]
    fixer.settings.notifications.item_expiring = False
    asyncio.run(notifier.notify_item_expiring_soon(lot("a", 23), "x", "y"))
    assert len(bot.sent) == 1


def test_screen_from_photo_notification_comes_as_new_message():
    class PhotoMessage:
        photo = [object()]

        def __init__(self):
            self.answered, self.deleted = [], False

        async def answer(self, text, reply_markup=None):
            self.answered.append(text)

        async def delete(self):
            self.deleted = True

        async def edit_text(self, *args, **kwargs):
            raise AssertionError("у фото нет текста")

    message = PhotoMessage()
    asyncio.run(safe_edit(message, "⬆️ Поднять в топ"))
    assert message.answered == ["⬆️ Поднять в топ"] and message.deleted


def test_update_screen_shows_versions():
    l10n = make_fixer().l10n
    text = update_versions_text(l10n, VersionInfo("fd10ee6", "Поиск по ID", "6bac635", "ID в сообщении"))
    assert "<code>fd10ee6</code> → <code>6bac635</code>" in text
    assert "Сейчас: <code>fd10ee6</code> — Поиск по ID" in text and "На GitHub: <code>6bac635</code>" in text
    text = update_versions_text(l10n, VersionInfo("6bac635", "ID", "6bac635", "ID"))
    assert text.startswith("✅ <b>Уже последняя версия</b>")
    text = update_versions_text(l10n, VersionInfo("6bac635", "ID", error="timeout"))
    assert "GitHub не ответил" in text and "6bac635" in text


def test_playerok_expired_message_shown_with_lot_and_not_duplicated(tmp_path, monkeypatch):
    from fixer.tg import notifications as notif
    from playerokapi.updater.events import NewMessageEvent

    monkeypatch.setattr(notif, "EXPIRED_NOTIFIED_FILE", str(tmp_path / "expired.json"))
    fixer = make_fixer()
    fixer.settings.notifications.new_message = True

    class Bot:
        def __init__(self):
            self.sent = []

        async def send_message(self, chat_id, text, reply_markup=None, **_):
            self.sent.append((text, reply_markup))
            return SimpleNamespace(chat=SimpleNamespace(id=chat_id), message_id=1)

    bot = Bot()
    notifier = Notifier(fixer, bot, SimpleNamespace(all_ids={1}))
    notifier._resolve_item_image = lambda item: asyncio.sleep(0, result=None)
    item = SimpleNamespace(id="it-1", name="🔥 Photoshop", price=299, game=SimpleNamespace(name="Adobe"),
                           category=SimpleNamespace(name="Софт"))
    message = SimpleNamespace(id="m1", user=None, event=None, event_by_user=None, moderator=None, deal=None,
                              images=[], file=None, buttons=[], item=item,
                              text="Ваш товар снят с продажи, так как истек срок выставления (30 дней).\n\n"
                                   "Выставите товар повторно.")
    system_chat = SimpleNamespace(id="system-chat", type=None, users=[], deals=[])
    asyncio.run(notifier.on_event(NewMessageEvent(None, system_chat, message)))
    text, markup = bot.sent[-1]
    assert text.split("</a>")[-1].startswith("⌛ <b>Лот снят с продажи</b>")
    assert "🎁 <b>Лот:</b> 🔥 Photoshop" in text and "Adobe → Софт" in text and "299 ₽" in text
    assert "истек срок выставления" in text
    assert [[b.callback_data for b in row] for row in markup.inline_keyboard] == [["it:pub:it-1", "close"]]
    # Проверка бота раз в 6 часов находит тот же лот — второго уведомления нет.
    asyncio.run(notifier.notify_item_expired(item))
    assert len(bot.sent) == 1
