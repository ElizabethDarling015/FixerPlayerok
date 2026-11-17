"""Шаблоны автоответчика: быстрые ответы продавца `!!команда` в чате (старый модуль удалён)."""
from fixer_helpers import make_fixer


def make_fixer_with(commands: dict[str, str]):
    fixer = make_fixer()
    fixer.autoresponse_config.commands = commands
    return fixer


def test_quick_command_matches_case_insensitive_prefix():
    from fixer.tg.handlers.chats import _match_quick_command, is_quick_command
    fixer = make_fixer_with({"!Цена": "100 руб.", "!помощь": "...", "!привет": "hi", "!привет всем": "hi all"})
    assert _match_quick_command(fixer, "!!цена") == ("!Цена", "100 руб.")
    assert _match_quick_command(fixer, "  !!ЦЕНА на аккаунт") == ("!Цена", "100 руб.")
    assert _match_quick_command(fixer, "!! привет") == ("!привет", "hi")          # пробел после !! — не ошибка
    assert _match_quick_command(fixer, "!!привет   всем") == ("!привет всем", "hi all")  # самая длинная
    assert _match_quick_command(fixer, "!!приветик") is None                      # не продолжение слова
    assert _match_quick_command(fixer, "!цена") is None       # одинарный «!» — обычный текст
    assert _match_quick_command(fixer, "!!неизвестная") is None
    assert is_quick_command("!!неизвестная") and not is_quick_command("!цена")


def test_unknown_quick_command_is_not_sent_to_buyer():
    import asyncio
    from types import SimpleNamespace
    from fixer.tg.handlers import chats

    fixer = make_fixer_with({"!привет": "Привет, $username!"})
    sent, reactions, replies = [], [], []
    fixer.account.send_message = lambda chat_id, text: sent.append(text)

    class Bot:
        async def set_message_reaction(self, chat_id, message_id, reaction, **_):
            reactions.append(reaction[0].emoji)

    class Msg:
        text = "!!пирвет"
        bot = Bot()
        chat = SimpleNamespace(id=1)
        message_id = 5

        async def reply(self, text, reply_markup=None):
            replies.append(text)

        async def answer(self, text, reply_markup=None):
            replies.append(text)

    class State:
        async def get_data(self):
            return {"chat_id": "pm-1"}

    asyncio.run(chats.on_chat_mode_message(Msg(), State(), fixer))
    assert sent == [] and reactions == ["🤷"]
    assert "Команды «!!пирвет» нет" in replies[0] and "!!привет" in replies[0]


def test_quick_command_variables_substitution():
    from fixer.tg.handlers.chats import _format_quick_response
    text = _format_quick_response("Привет, $username! Чат: $chat_id, $date $time", username="buyer99", chat_id="c-7")
    assert text.startswith("Привет, buyer99! Чат: c-7, ")
    assert "$date" not in text and "$time" not in text


def test_old_autoresponse_module_and_toggle_are_gone():
    from fixer.modules import build_modules
    from fixer.settings import ModulesSettings
    assert "autoresponse" not in ModulesSettings.model_fields
    # Старый ключ в main.toml не ломает загрузку.
    modules = ModulesSettings.model_validate({"autoresponse": True, "autorestore": False, "online": False})
    assert not hasattr(modules, "autorestore") and modules.autodelivery is True
    assert modules.online is False  # «Вечный онлайн» — снова настоящий тумблер
    assert all(m.name != "autoresponse" for m in build_modules(make_fixer()))
