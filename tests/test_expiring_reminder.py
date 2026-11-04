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
    items = [lot("a", 23), lot("b", 2.25), lot("c", 30), lot("d", -1)]
    fixer.account.get_my_items = lambda status, count, cursor: SimpleNamespace(
        items=[it for it in items if it.status in status], page_info=None)
    return ShowcaseModule(fixer), fixer, items


def test_reminder_once_per_listing_period(module):
    mod, fixer, items = module
    sent = asyncio.run(mod.check_expiring(NOW))
    assert [it.id for it in sent] == ["a", "b"]
    assert [left for _, _, left in fixer.notifier.sent] == ["23 ч", "2 ч 15 мин"]
    # Следующий час — те же лоты не повторяются.
    assert asyncio.run(mod.check_expiring(NOW + datetime.timedelta(hours=1))) == []
    # Лот подняли (новый срок), потом он снова подошёл к снятию — напоминание придёт снова.
    items[0].status_expiration_date = (NOW + datetime.timedelta(days=30, hours=20)).isoformat()
    assert asyncio.run(mod.check_expiring(NOW + datetime.timedelta(days=30))) != []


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
