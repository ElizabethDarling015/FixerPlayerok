"""«📖 Прочитать все» и «🕒 время сводки» в «Глобальных переключателях» (всё на моках, без сети)."""
from __future__ import annotations

import time
from types import SimpleNamespace

import pytest

from fixer.tg.handlers import digest_time, read_all
from fixer.tg.handlers.menu import build_toggles_menu
from fixer_helpers import make_fixer


def _buttons(markup):
    return {b.callback_data: b.text for row in markup.inline_keyboard for b in row}


def _chat(chat_id, unread, username=None):
    user = SimpleNamespace(id=f"u-{chat_id}", username=username or f"buyer-{chat_id}", raw_role="USER", role=None)
    return SimpleNamespace(id=chat_id, unread_messages_counter=unread, type=None,
                           users=[user], participants=[user])


def _page(chats, cursor=None):
    return SimpleNamespace(chats=chats, page_info=SimpleNamespace(end_cursor=cursor, has_next_page=bool(cursor)))


class _Account:
    """Фейковый Account: список чатов страницами (с поддержкой и уведомлениями), отметки."""

    def __init__(self, pages=(), unread_total=0, fail=()):
        self.id = "me-id"
        self.username = "seller"
        self.profile = SimpleNamespace(unread_chats_counter=unread_total,
                                       support_chat_id="support-chat", system_chat_id="system-chat")
        self.pages = list(pages)
        self.fail = set(fail)
        self.list_requests = 0
        self.marked: list[str] = []

    def get_chat(self, chat_id):
        # Как у настоящего Playerok для чата уведомлений: 404. «Прочитать все» его не зовёт.
        raise AssertionError("запрос chat не нужен")

    def get_chats(self, count=20, after_cursor=None):
        index = self.list_requests
        self.list_requests += 1
        return self.pages[index] if index < len(self.pages) else _page([])

    def mark_chat_as_read(self, chat_id):
        if chat_id in self.fail:
            raise RuntimeError("boom")
        self.marked.append(chat_id)
        self.profile.unread_chats_counter = max(0, self.profile.unread_chats_counter - 1)  # как Account


class _Message:
    def __init__(self):
        self.chat, self.message_id = SimpleNamespace(id=1), 500
        self.screens: list[tuple[str, object]] = []

    async def edit_text(self, text, reply_markup=None, **_):
        self.screens.append((text, reply_markup))


class _Query:
    def __init__(self, data, message=None):
        self.data, self.message = data, message or _Message()
        self.answers: list[tuple[tuple, dict]] = []

    async def answer(self, *args, **kwargs):
        self.answers.append((args, kwargs))


@pytest.fixture(autouse=True)
def _fast(monkeypatch):
    monkeypatch.setattr(read_all, "MARK_PAUSE", 0)
    read_all._pending.clear()
    read_all._running = False


# ----------------------------------------------------------------------
# Кнопки в «Глобальных переключателях»
# ----------------------------------------------------------------------

def test_read_all_button_shows_unread_count():
    fixer = make_fixer()
    fixer.account.profile.unread_chats_counter = 7
    _, markup = build_toggles_menu(fixer)
    assert _buttons(markup)["ra"] == "📖 Прочитать все (7)"
    fixer.account.profile.unread_chats_counter = 0
    _, markup = build_toggles_menu(fixer)
    assert _buttons(markup)["ra"] == "📖 Прочитать все"


def test_digest_time_button_shows_current_time():
    fixer = make_fixer()
    fixer.settings.digest.time = "20:30"
    _, markup = build_toggles_menu(fixer)
    assert _buttons(markup)["dg:time"] == "🕒 20:30"


def test_toggles_menu_without_playerok():
    fixer = make_fixer()
    fixer.account = None  # офлайн: кнопка без числа, меню не падает
    _, markup = build_toggles_menu(fixer)
    assert _buttons(markup)["ra"] == "📖 Прочитать все"


# ----------------------------------------------------------------------
# Поиск непрочитанных
# ----------------------------------------------------------------------

def test_find_includes_support_and_system_and_stops_when_all_found():
    account = _Account(pages=[
        _page([_chat("a", 1), _chat("system-chat", 1), _chat("b", 0)], cursor="p2"),
        _page([_chat("c", 3), _chat("support-chat", 2)], cursor="p3"),
        _page([_chat("d", 1)]),
    ])
    found = read_all.find_unread_chats(account, expected=4)
    # Поддержка и уведомления — первыми; без запроса chat (у уведомлений он 404).
    assert [c.id for c in found] == ["support-chat", "system-chat", "a", "c"]
    assert account.list_requests == 2  # нашли все 4 — третью страницу не листаем


def test_find_without_counter_reads_until_last_page():
    account = _Account(pages=[_page([_chat("a", 1)], cursor="p2"), _page([_chat("d", 1)])])
    found = read_all.find_unread_chats(account, expected=None)
    assert [c.id for c in found] == ["a", "d"] and account.list_requests == 2


# ----------------------------------------------------------------------
# Нажатия: подтверждение → отметка
# ----------------------------------------------------------------------

async def test_confirm_then_mark_only_listed_chats():
    fixer = make_fixer()
    fixer.account = _Account(pages=[_page([_chat("a", 1, "Valkuz"), _chat("b", 0), _chat("support-chat", 2)])],
                             unread_total=2)
    message = _Message()
    await read_all.cb_read_all(_Query("ra", message), fixer)
    text, markup = message.screens[-1]
    assert "<b>2</b>" in text and "🛟 Поддержка 🔸2" in text and "Valkuz 🔸1" in text
    assert [[b.callback_data for b in row] for row in markup.inline_keyboard] == [["ra:go", "gl"]]
    assert fixer.account.marked == []  # без «✅» ничего не отмечено

    await read_all.cb_read_all_go(_Query("ra:go", message), fixer)
    assert fixer.account.marked == ["support-chat", "a"]
    text, markup = message.screens[-1]
    assert text.startswith("✅") and "<b>2</b>" in text
    assert "gl" in _buttons(markup) and fixer.account.profile.unread_chats_counter == 0


async def test_partial_failure_is_reported():
    fixer = make_fixer()
    fixer.account = _Account(pages=[_page([_chat("a", 1), _chat("b", 1)])], unread_total=2, fail={"b"})
    message = _Message()
    await read_all.cb_read_all(_Query("ra", message), fixer)
    await read_all.cb_read_all_go(_Query("ra:go", message), fixer)
    text, _ = message.screens[-1]
    assert fixer.account.marked == ["a"] and "1</b> из 2" in text and "Не удалось: 1" in text


async def test_nothing_unread_is_an_alert_without_requests():
    fixer = make_fixer()
    fixer.account = _Account(unread_total=0)
    query = _Query("ra")
    await read_all.cb_read_all(query, fixer)
    assert query.answers[-1][1].get("show_alert") and "нет" in query.answers[-1][0][0]
    assert fixer.account.list_requests == 0 and fixer.account.marked == []


async def test_go_after_restart_shows_list_again_instead_of_marking():
    fixer = make_fixer()
    fixer.account = _Account(pages=[_page([_chat("a", 1)])], unread_total=1)
    message = _Message()
    await read_all.cb_read_all_go(_Query("ra:go", message), fixer)  # списка в памяти нет
    assert fixer.account.marked == [] and "Отметить их прочитанными" in message.screens[-1][0]


# ----------------------------------------------------------------------
# Время сводки
# ----------------------------------------------------------------------

@pytest.mark.parametrize("raw, expected", [
    ("20:30", "20:30"), ("9:05", "09:05"), ("20.30", "20:30"), ("20 30", "20:30"), (" 21 ", "21:00"),
    ("24:00", None), ("20:60", None), ("вечером", None), ("", None), ("2030", None),
])
def test_parse_time(raw, expected):
    assert digest_time.parse_time(raw) == expected


class _State:
    def __init__(self, data):
        self.data, self.cleared = dict(data), False

    async def get_data(self):
        return dict(self.data)

    async def update_data(self, **kw):
        self.data.update(kw)

    async def clear(self):
        self.cleared, self.data = True, {}


class _Bot:
    def __init__(self):
        self.edits = []

    async def edit_message_text(self, text, chat_id=None, message_id=None, reply_markup=None, **_):
        self.edits.append((message_id, text))


class _Msg:
    def __init__(self, text, bot, reply=None):
        self.text, self.reply_to_message, self.bot = text, reply, bot
        self.chat, self.message_id, self.deleted, self.answers = SimpleNamespace(id=1), 77, False, []

    async def answer(self, text, **_):
        self.answers.append(text)
        return self

    async def delete(self):
        self.deleted = True


async def test_digest_time_saved_in_same_message(monkeypatch):
    from aiogram.dispatcher.event.bases import SkipHandler

    saved = []
    monkeypatch.setattr(digest_time, "save_main_settings", lambda s: saved.append(s.digest.time))
    fixer = make_fixer()
    bot = _Bot()
    state = _State({"since": time.time(), "panel": [1, 555]})

    msg = _Msg("20.30", bot)
    await digest_time.on_digest_time(msg, state, fixer)
    assert saved == ["20:30"] and fixer.settings.digest.time == "20:30"
    # Ваше сообщение удалено, итог — в том же сообщении бота (id 555), нового нет.
    assert msg.deleted and msg.answers == []
    assert bot.edits[-1][0] == 555 and "20:30" in bot.edits[-1][1] and bot.edits[-1][1].startswith("✅")

    bad = _Msg("в восемь", bot)
    await digest_time.on_digest_time(bad, state, fixer)
    assert bad.deleted and bot.edits[-1][1].startswith("⚠️") and saved == ["20:30"]

    state = _State({"since": time.time(), "panel": [1, 555]})  # reply на уведомление — не время
    with pytest.raises(SkipHandler):
        await digest_time.on_digest_time(_Msg("ответ", bot, reply=object()), state, fixer)
    assert state.cleared and saved == ["20:30"]


# ----------------------------------------------------------------------
# Счётчик «Новые сообщения» в меню — сразу после «Прочитано»
# ----------------------------------------------------------------------

def _account(unread_total, counters):
    from unittest.mock import MagicMock
    from playerokapi.account import Account
    account = Account.__new__(Account)
    account.profile = SimpleNamespace(unread_chats_counter=unread_total)
    account._unread_counters = dict(counters)
    account._query = MagicMock(side_effect=lambda name, variables: {
        "markChatAsRead": {"id": variables["input"]["chatId"], "unreadMessagesCounter": 0}})
    return account


def test_mark_read_decrements_menu_counter_at_once():
    account = _account(2, {"a": 1, "b": 0})
    account.mark_chat_as_read("a")
    assert account.profile.unread_chats_counter == 1  # без ожидания опроса профиля
    account.mark_chat_as_read("b")  # чат и так был прочитан — счётчик не трогаем
    assert account.profile.unread_chats_counter == 1
    account.mark_chat_as_read("unknown")  # счётчик чата неизвестен — считаем, что был непрочитан
    assert account.profile.unread_chats_counter == 0
    account.mark_chat_as_read("c")  # ниже нуля не уходит
    assert account.profile.unread_chats_counter == 0


def test_main_menu_shows_zero_after_read():
    from fixer.tg.handlers.menu import build_main_menu
    fixer = make_fixer()
    account = _account(1, {"a": 3})
    fixer.account.profile.unread_chats_counter = 1
    account.profile = fixer.account.profile
    account.mark_chat_as_read("a")
    text, _ = build_main_menu(fixer)
    assert "Новые сообщения: <b>0</b>" in text
