"""Флоу ввода токена: все стадии в одном сообщении, отмена с «Закрыть», кнопка в настройках."""
from __future__ import annotations

import asyncio

from fixer.tg.handlers.system import build_system_menu
from fixer.tg.handlers import token_update

from fixer_helpers import make_fixer

#: JWT-подобный токен: три base64url-части, payload без exp (проверку сервера подменяет тест).
VALID_TOKEN = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ4In0.c2ln"


class FakeFlowMsg:
    """Сообщение, в котором живёт флоу: пишет правки текста и разметки на место."""

    def __init__(self, chat_id=42, fail_edit=False):
        self.chat = type("Chat", (), {"id": chat_id})()
        self.message_id = 100
        self.fail_edit = fail_edit
        self.edits: list[tuple[str, object]] = []

    async def edit_text(self, text, reply_markup=None, **kwargs):
        if self.fail_edit:
            raise RuntimeError("message can't be edited")
        self.edits.append((text, reply_markup))


class FakeBot:
    def __init__(self):
        self.sent: list[tuple[int, str, object]] = []

    async def send_message(self, chat_id, text, reply_markup=None, **kwargs):
        self.sent.append((chat_id, text, reply_markup))
        return FakeFlowMsg(chat_id)


class FakeQuery:
    def __init__(self, message):
        self.message = message
        self.answered = False

    async def answer(self):
        self.answered = True


class FakeUserMsg:
    def __init__(self, chat_id, text):
        self.chat = type("Chat", (), {"id": chat_id})()
        self.text = text
        self.deleted = False

    async def delete(self):
        self.deleted = True


class FakeProbe:
    """Подменяет playerokapi.Account: сервер токен принял."""

    username = "Bez Limit"

    def __init__(self, **kwargs):
        self.kwargs = kwargs

    def get(self):
        return self


def make_env():
    fixer = make_fixer()
    fixer._playerok_connecting = False
    fixer.playerok_connected = True
    fixer.token_input_mode = set()
    fixer.token_input_msg = {}
    fixer.bot = FakeBot()
    fixer._resolve_playerok_proxy_url = lambda: None
    restarts = []

    async def fake_restart():
        restarts.append(True)

    fixer.restart_playerok_connection = fake_restart
    return fixer, restarts


def test_update_button_edits_same_message():
    """«Обновить токен» в алерте: сообщение редактируется в подсказку, нового нет."""
    fixer, _ = make_env()
    msg = FakeFlowMsg(chat_id=42)
    query = FakeQuery(msg)
    asyncio.run(token_update.cb_token_update(query, fixer))
    assert query.answered
    assert fixer.token_input_mode == {42}
    assert fixer.token_input_msg[42] is msg
    assert fixer.bot.sent == []  # стадия не создаёт новое сообщение
    assert len(msg.edits) == 1
    text, markup = msg.edits[0]
    assert "cookies" in text
    assert markup.inline_keyboard[0][0].callback_data == "tok:cancel"


def test_update_button_old_message_falls_back():
    """Сообщение старше 48 ч Telegram не редактирует — подсказка уходит новым сообщением."""
    fixer, _ = make_env()
    query = FakeQuery(FakeFlowMsg(chat_id=7, fail_edit=True))
    asyncio.run(token_update.cb_token_update(query, fixer))
    assert fixer.token_input_mode == {7}
    assert len(fixer.bot.sent) == 1 and fixer.bot.sent[0][0] == 7
    assert fixer.token_input_msg[7] is not query.message


def test_cancel_shows_close_button():
    """Отмена ввода: в том же сообщении текст «отменено» и одна кнопка «Закрыть»."""
    fixer, _ = make_env()
    msg = FakeFlowMsg(chat_id=42)
    fixer.token_input_mode.add(42)
    fixer.token_input_msg[42] = msg
    asyncio.run(token_update.cb_token_cancel(FakeQuery(msg), fixer))
    assert fixer.token_input_mode == set()
    assert 42 not in fixer.token_input_msg
    text, markup = msg.edits[-1]
    assert "отменён" in text
    buttons = [b for row in markup.inline_keyboard for b in row]
    assert len(buttons) == 1
    assert buttons[0].callback_data == "close"
    assert "Закрыть" in buttons[0].text


def test_settings_menu_has_update_token_button():
    """В меню настроек на месте заглушки «➖» стоит «🔑 Обновить токен» (callback tok:update)."""
    fixer, _ = make_env()
    text, markup = build_system_menu(fixer)
    buttons = [b for row in markup.inline_keyboard for b in row]
    update_buttons = [b for b in buttons if b.callback_data == "tok:update"]
    assert len(update_buttons) == 1
    assert update_buttons[0].text == fixer.l10n("token_btn_update")
    assert all(b.callback_data != "noop" for b in buttons)  # заглушки больше нет
    assert "🔑 Обновить токен" in text


def test_flow_bad_format_edits_same_message():
    """Не-токен: правка того же сообщения, новое не шлётся, ввод продолжается."""
    fixer, _ = make_env()
    flow = FakeFlowMsg(chat_id=42)
    fixer.token_input_mode.add(42)
    fixer.token_input_msg[42] = flow
    user_msg = FakeUserMsg(42, "привет")
    asyncio.run(token_update.on_token_message(user_msg, fixer))
    assert user_msg.deleted
    assert fixer.bot.sent == []
    assert len(flow.edits) == 1
    text, markup = flow.edits[0]
    assert "не принят" in text
    assert markup.inline_keyboard[0][0].callback_data == "tok:cancel"
    assert 42 in fixer.token_input_mode  # ждём дальше


def test_flow_success_all_stages_in_one_message(monkeypatch):
    """Годный токен: подсказка → «проверяю» → «принят» — правками одного сообщения."""
    fixer, restarts = make_env()
    monkeypatch.setattr(token_update, "Account", FakeProbe)
    saved = {}
    monkeypatch.setattr(token_update, "save_main_settings",
                        lambda settings: saved.update(cookies=settings.playerok.cookies))
    flow = FakeFlowMsg(chat_id=42)
    fixer.token_input_mode.add(42)
    fixer.token_input_msg[42] = flow
    asyncio.run(token_update.on_token_message(FakeUserMsg(42, VALID_TOKEN), fixer))
    assert len(flow.edits) == 2  # «проверяю…» и «принят»
    checking_text, checking_markup = flow.edits[0]
    assert "роверяю" in checking_text and checking_markup is None
    applied_text, applied_markup = flow.edits[1]
    assert "Bez Limit" in applied_text
    buttons = [b for row in applied_markup.inline_keyboard for b in row]
    assert [b.callback_data for b in buttons] == ["close"]
    assert saved["cookies"] == f"token={VALID_TOKEN}"
    assert fixer.token_input_mode == set()
    assert restarts == [True]
    assert fixer.bot.sent == []  # ни одного нового сообщения за весь флоу


def test_flow_rejected_keeps_waiting_with_cancel(monkeypatch):
    """Сервер не принял токен: правка с ошибкой и «Отменить ввод», ввод продолжается."""
    from playerokapi.common.exceptions import UnauthorizedError

    class DeadProbe:
        username = None

        def __init__(self, **kwargs):
            pass

        def get(self):
            raise UnauthorizedError(cause="token просрочен")

    fixer, _ = make_env()
    monkeypatch.setattr(token_update, "Account", DeadProbe)
    flow = FakeFlowMsg(chat_id=42)
    fixer.token_input_mode.add(42)
    fixer.token_input_msg[42] = flow
    asyncio.run(token_update.on_token_message(FakeUserMsg(42, VALID_TOKEN), fixer))
    text, markup = flow.edits[-1]
    assert "ервер не принял" in text
    assert markup.inline_keyboard[0][0].callback_data == "tok:cancel"
    assert 42 in fixer.token_input_mode


def test_flow_network_error_is_not_a_token_problem(monkeypatch):
    """Сетевой сбой: правка с текстом о сети, режим ввода остался, кнопки на месте."""
    from playerokapi.common.exceptions import RequestSendingError

    class NetProbe:
        def __init__(self, **kwargs):
            pass

        def get(self):
            raise RequestSendingError("http://x", "timeout")

    fixer, _ = make_env()
    monkeypatch.setattr(token_update, "Account", NetProbe)
    flow = FakeFlowMsg(chat_id=42)
    fixer.token_input_mode.add(42)
    fixer.token_input_msg[42] = flow
    asyncio.run(token_update.on_token_message(FakeUserMsg(42, VALID_TOKEN), fixer))
    text, markup = flow.edits[-1]
    assert "Сеть недоступна" in text
    assert markup.inline_keyboard[0][0].callback_data == "tok:cancel"
    assert 42 in fixer.token_input_mode
