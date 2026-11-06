"""Кнопка «Прочитано» в разделе чатов: алерт при быстром ответе Playerok,
обновляемое уведомление при медленном (всё на моках, без сети)."""
from __future__ import annotations

import asyncio
import time
from types import SimpleNamespace

import pytest

from fixer.localization import L10n
from fixer.tg.handlers import chats


class FakeNote:
    def __init__(self, text, reply_markup):
        self.text = text
        self.reply_markup = reply_markup
        self.edits: list[str] = []

    async def edit_text(self, text, reply_markup=None):
        self.edits.append(text)


class FakeMessage:
    def __init__(self):
        self.sent: list[FakeNote] = []

    async def answer(self, text, reply_markup=None):
        note = FakeNote(text, reply_markup)
        self.sent.append(note)
        return note


class FakeQuery:
    def __init__(self, data):
        self.data = data
        self.message = FakeMessage()
        self.answers: list[tuple[tuple, dict]] = []

    async def answer(self, *args, **kwargs):
        self.answers.append((args, kwargs))


def make_fixer(delay: float, fail: bool = False):
    def mark(chat_id):
        time.sleep(delay)
        if fail:
            raise RuntimeError("boom")

    return SimpleNamespace(account=SimpleNamespace(mark_chat_as_read=mark), l10n=L10n("ru"))


async def _wait_background():
    while chats._background_tasks:
        await asyncio.gather(*list(chats._background_tasks))


@pytest.fixture(autouse=True)
def short_timeout(monkeypatch):
    monkeypatch.setattr(chats, "READ_SOFT_TIMEOUT", 0.2)


async def test_fast_success_shows_alert():
    q = FakeQuery("chat:read:c1")
    await chats.cb_chat_read(q, make_fixer(0))
    assert q.answers == [(("✅ Чат отмечен прочитанным.",), {"show_alert": True})]
    assert q.message.sent == []


async def test_fast_failure_shows_alert():
    q = FakeQuery("chat:read:c1")
    await chats.cb_chat_read(q, make_fixer(0, fail=True))
    (args, kwargs), = q.answers
    assert args[0].startswith("⚠️ Не удалось") and kwargs == {"show_alert": True}
    assert q.message.sent == []


async def test_slow_success_updates_same_note():
    q = FakeQuery("chat:read:c1")
    await chats.cb_chat_read(q, make_fixer(0.5))
    assert q.answers == [((), {})]          # «часики» сняты без алерта
    note, = q.message.sent
    assert note.text.startswith("⚠️ Playerok не ответил вовремя")
    assert note.reply_markup.inline_keyboard[0][0].callback_data == "close"
    await _wait_background()
    assert len(note.edits) == 1
    first, second = note.edits[0].split("\n")
    assert first == note.text
    assert second.startswith("✅ Ответил, время выполнения")


async def test_slow_failure_updates_same_note():
    q = FakeQuery("chat:read:c1")
    await chats.cb_chat_read(q, make_fixer(0.5, fail=True))
    note, = q.message.sent
    await _wait_background()
    assert note.edits[0].split("\n")[1].startswith("❌ Не удалось")


def test_links_in_chat_history_are_monospace():
    from fixer.tg.handlers.chats import mono_links
    text = mono_links("macos: https://www.mediafire.com/file/7ex/LightBurn.dmg/file - ок, и &amp; ещё")
    assert text == "macos: <code>https://www.mediafire.com/file/7ex/LightBurn.dmg/file</code> - ок, и &amp; ещё"
    assert mono_links("без ссылок") == "без ссылок"


def test_bot_disables_link_previews_everywhere():
    import inspect

    from fixer.tg import bot
    assert "link_preview_is_disabled=True" in inspect.getsource(bot.setup_telegram)


def test_chat_photo_sent_once_with_close_button(monkeypatch):
    """Картинка покупателя приходит и в images, и в file — бот шлёт её один раз, с «❌ Закрыть»."""
    import asyncio as _asyncio
    from types import SimpleNamespace as _N

    from fixer.tg.handlers import chats as ch
    from fixer_helpers import make_fixer as _make_fixer

    fixer = _make_fixer()
    me = _N(id="me-id", username="seller", raw_role="USER", role=None)
    buyer = _N(id="b1", username="Valkuz", raw_role="USER", role=None)
    chat = _N(id="c1", type=None, users=[me, buyer], deals=[])
    msg = _N(id="m1", text=None, user=buyer, created_at="2026-10-22T19:51:00.000Z", event=None, item=None,
             images=[_N(url="https://cdn/a.png")], file=_N(url="https://cdn/a-file.png", mime="image/png"),
             event_by_user=None, moderator=None, deal=None, buttons=[])

    async def get_chat(fixer_, chat_id):
        return chat

    async def get_messages(fixer_, chat_id):
        return _N(messages=[msg])

    monkeypatch.setattr(ch, "_get_chat", get_chat)
    monkeypatch.setattr(ch, "_get_messages", get_messages)
    photos = []

    class Msg:
        async def edit_text(self, *a, **k):
            pass

        async def answer_photo(self, photo, reply_markup=None, **k):
            photos.append((photo, [b.callback_data for row in reply_markup.inline_keyboard for b in row]))

    _asyncio.run(ch._render_chat_view(_N(message=Msg()), fixer, "c1", None))
    assert photos == [("https://cdn/a.png", ["close"])]


def _chat_view_harness(monkeypatch, get_chat, chats_pages, messages):
    import asyncio as _asyncio
    from types import SimpleNamespace as _N

    from fixer.tg.handlers import chats as ch
    from fixer_helpers import make_fixer as _make_fixer

    fixer = _make_fixer()
    pages = list(chats_pages)

    def get_chats(count=24, after_cursor=None):
        if isinstance(pages[0], Exception):
            raise pages[0]
        return pages.pop(0)

    fixer.account = _N(id="me-id", profile=None, get_chats=get_chats)

    async def get_messages(fixer_, chat_id):
        return messages

    monkeypatch.setattr(ch, "_get_chat", get_chat)
    monkeypatch.setattr(ch, "_get_messages", get_messages)
    edited = []

    class Msg:
        async def edit_text(self, text, *a, **k):
            edited.append(text)

        async def answer_photo(self, *a, **k):
            pass

    _asyncio.run(ch._render_chat_view(_N(message=Msg()), fixer, "c1", None))
    return edited


def _buyer_msg(text="Добрый день, вхожу"):
    from types import SimpleNamespace as _N
    buyer = _N(id="b1", username="tLenggxx", raw_role="USER", role=None)
    return buyer, _N(id="m1", text=text, user=buyer, created_at="2026-11-05T15:56:05.000Z", event=None,
                     item=None, images=[], file=None, event_by_user=None, moderator=None, deal=None, buttons=[])


def test_chat_view_opens_when_chat_query_404(monkeypatch):
    """`chat` у Playerok отвечает 404 (удалённый лот в сделке чата) — чат берётся из списка, переписка видна."""
    from types import SimpleNamespace as _N

    buyer, msg = _buyer_msg()
    listed = _N(id="c1", type=None, users=[buyer], deals=[])

    async def get_chat(fixer_, chat_id):
        raise RuntimeError("Не удалось найти в базе данных запись с указанным айди")

    page = _N(chats=[_N(id="other", type=None, users=[], deals=[]), listed],
              page_info=_N(has_next_page=False, end_cursor=None))
    edited = _chat_view_harness(monkeypatch, get_chat, [page], _N(messages=[msg]))
    assert edited and "tLenggxx" in edited[0] and "Добрый день, вхожу" in edited[0]


def test_chat_view_opens_without_chat_and_list(monkeypatch):
    """Ни чата, ни списка — собеседник берётся из авторов сообщений."""
    from types import SimpleNamespace as _N

    buyer, msg = _buyer_msg()

    async def get_chat(fixer_, chat_id):
        raise RuntimeError("404")

    edited = _chat_view_harness(monkeypatch, get_chat, [RuntimeError("down")], _N(messages=[msg]))
    assert edited and "tLenggxx" in edited[0] and "Добрый день, вхожу" in edited[0]


def test_pinned_chats_listed_without_chat_query(monkeypatch):
    """Поддержка и уведомления в списке без запроса `chat` (у уведомлений он падает с 404)."""
    import asyncio as _asyncio
    from types import SimpleNamespace as _N

    from fixer.tg.handlers import chats as ch
    from fixer_helpers import make_fixer as _make_fixer

    fixer = _make_fixer()
    profile = _N(support_chat_id="sup", system_chat_id="sys")
    support = _N(id="sup", type=None, users=[], deals=[], unread_messages_counter=2)
    buyer = _N(id="c1", type=None, users=[_N(id="b1", username="tLenggxx", raw_role="USER", role=None)],
               deals=[], unread_messages_counter=0)
    page = _N(chats=[support, buyer], page_info=_N(has_next_page=False, end_cursor=None))
    fixer.account = _N(id="me-id", profile=profile, get_chats=lambda count=24, after_cursor=None: page)

    async def get_chat(fixer_, chat_id):
        raise AssertionError("запрос chat для закреплённых не нужен")

    monkeypatch.setattr(ch, "_get_chat", get_chat)
    edited = []

    class Msg:
        async def edit_text(self, text, reply_markup=None, **k):
            edited.append([b.text for row in reply_markup.inline_keyboard for b in row])

    class Query:
        data = "chats"
        message = Msg()

        async def answer(self, *a, **k):
            pass

    _asyncio.run(ch.cb_chats_list(Query(), fixer))
    buttons = edited[0]
    assert any("🔸2" in b for b in buttons)  # поддержка — из списка, с непрочитанными
    assert len([b for b in buttons if "📌" in b]) == 2  # уведомлений в списке нет, но кнопка есть
    assert any("tLenggxx" in b for b in buttons)


def test_notifications_chat_opens_without_chat_query(monkeypatch):
    """Чат уведомлений открывается одним запросом сообщений, без `chat` и без перебора списка."""
    from types import SimpleNamespace as _N

    from fixer.tg.handlers import chats as ch
    from fixer_helpers import make_fixer as _make_fixer

    fixer = _make_fixer()
    fixer.account = _N(id="me-id", profile=_N(support_chat_id="sup", system_chat_id="sys"),
                       get_chats=lambda **k: (_ for _ in ()).throw(AssertionError("список не нужен")))

    async def get_chat(fixer_, chat_id):
        raise AssertionError("запрос chat не нужен")

    msg = _N(id="m1", text="Сделка завершена", user=None, created_at="2026-11-05T15:56:05.000Z", event=None,
             item=None, images=[], file=None, event_by_user=None, moderator=None, deal=None, buttons=[])

    async def get_messages(fixer_, chat_id):
        return _N(messages=[msg])

    monkeypatch.setattr(ch, "_get_chat", get_chat)
    monkeypatch.setattr(ch, "_get_messages", get_messages)
    edited = []

    class Msg:
        async def edit_text(self, text, *a, **k):
            edited.append(text)

    import asyncio as _asyncio
    _asyncio.run(ch._render_chat_view(_N(message=Msg()), fixer, "sys", None))
    assert "Сделка завершена" in edited[0] and "Уведомления" in edited[0]


def test_broken_chat_requested_once(monkeypatch):
    """Чат, который Playerok не отдаёт (404), второй раз не запрашивается."""
    import asyncio as _asyncio
    from types import SimpleNamespace as _N

    from fixer.tg.handlers import chats as ch
    from playerokapi.common.exceptions import RequestPlayerokError

    calls = []

    async def get_chat(fixer_, chat_id):
        calls.append(chat_id)
        raise RequestPlayerokError(_N(status_code=404, text="", json=lambda: {"errors": [{"message": "нет"}]}))

    monkeypatch.setattr(ch, "_get_chat", get_chat)
    monkeypatch.setattr(ch, "_BROKEN_CHATS", {})
    now = [1000.0]
    monkeypatch.setattr(ch.time, "monotonic", lambda: now[0])
    fixer = _N()
    assert _asyncio.run(ch._try_get_chat(fixer, "x")) is None
    assert _asyncio.run(ch._try_get_chat(fixer, "x")) is None
    assert calls == ["x"]
    # 404 у свежей сделки временный: через BROKEN_CHAT_TTL чат запрашивается снова.
    now[0] += ch.BROKEN_CHAT_TTL + 1
    assert _asyncio.run(ch._try_get_chat(fixer, "x")) is None
    assert calls == ["x", "x"]


def _long_notifications(n, text_len=600):
    from types import SimpleNamespace as _N
    msgs = []
    for i in range(n):
        item = _N(slug=f"bd684d50db0b-cgpt-plus-lichnyy-akkaunt-{i}", name="🔑 ЧАТГПТ PLUS ⭐️ ЛИЧНЫЙ АККАУНТ ⚡️ АВТОВЫДАЧА")
        msgs.append(_N(id=f"m{i}", text=f"{i:02d} Ваш товар заблокирован. <Причина> & " + "ж" * text_len, user=None,
                       created_at=f"2026-11-0{1 + i // 10}T1{i % 10}:00:00.000Z", event=None, item=item, images=[],
                       file=None, event_by_user=None, moderator=None, deal=None, buttons=[]))
    return _N(messages=msgs)


def _system_fixer():
    from types import SimpleNamespace as _N
    from fixer_helpers import make_fixer as _make_fixer
    fixer = _make_fixer()
    fixer.account = _N(id="me-id", profile=_N(support_chat_id="sup", system_chat_id="sys"))
    return fixer


def test_chat_view_pages_fit_telegram_limit():
    """24 длинных уведомления: каждая страница влезает в лимит Telegram, ни одно не потеряно."""
    from fixer.tg.handlers import chats as ch

    fixer = _system_fixer()
    messages = _long_notifications(24)
    text, kb, _ = ch.build_chat_view(fixer, ch._pinned_stub("sys"), messages, None)
    pages = int(text.split("Стр. ")[1].split("/")[1].split("<")[0])
    assert pages > 3  # по 8 на страницу было бы 3 — и все не влезали
    seen = []
    for page in range(pages):
        text, kb, _ = ch.build_chat_view(fixer, ch._pinned_stub("sys"), messages, page)
        assert ch._visible_len(text) <= ch.TG_TEXT_LIMIT
        seen += [i for i in range(24) if f"{i:02d} Ваш товар" in text]
    assert seen == list(range(24))  # по порядку, от старых к новым
    # Открывается последняя страница — с самым новым сообщением.
    text, _, _ = ch.build_chat_view(fixer, ch._pinned_stub("sys"), messages, None)
    assert "23 Ваш товар" in text and "&lt;Причина&gt; &amp;" in text


def test_chat_view_truncates_huge_message():
    """Одно сообщение длиннее страницы обрезается с пометкой, экран всё равно в лимите."""
    from fixer.tg.handlers import chats as ch

    fixer = _system_fixer()
    messages = _long_notifications(2, text_len=6000)
    for page in (None, 0):
        text, _, _ = ch.build_chat_view(fixer, ch._pinned_stub("sys"), messages, page)
        assert ch._visible_len(text) <= ch.TG_TEXT_LIMIT
        assert "сообщение обрезано" in text
        assert text.count("<b>") == text.count("</b>")  # разметка не порвана


def test_chat_view_short_messages_keep_8_per_page():
    """Короткие сообщения — как раньше, по 8 на страницу."""
    from fixer.tg.handlers import chats as ch

    fixer = _system_fixer()
    messages = _long_notifications(16, text_len=10)
    text, _, _ = ch.build_chat_view(fixer, ch._pinned_stub("sys"), messages, None)
    assert "Стр. 2/2" in text
    assert sum(f"{i:02d} Ваш товар" in text for i in range(16)) == 8


def test_safe_edit_logs_rejected_text(monkeypatch):
    """Telegram отклонил экран (не «не изменилось») — это видно в логе, а не тишина."""
    import asyncio as _asyncio

    from aiogram.exceptions import TelegramBadRequest

    from fixer.tg.handlers import common

    warnings = []
    monkeypatch.setattr(common.logger, "warning", lambda msg, *a: warnings.append(msg.format(*a)))

    class Msg:
        photo = None

        def __init__(self, error):
            self.error = error

        async def edit_text(self, *a, **k):
            raise TelegramBadRequest(method=None, message=self.error)

    _asyncio.run(common.safe_edit(Msg("Bad Request: message is not modified"), "x"))
    assert warnings == []
    _asyncio.run(common.safe_edit(Msg("Bad Request: message is too long"), "x"))
    assert len(warnings) == 1 and "message is too long" in warnings[0]
