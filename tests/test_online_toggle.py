"""«Вечный онлайн»: выключен — Runner не запрашивает профиль (он ставит «в сети»), меню честно
показывает возраст баланса, а счётчик непрочитанных чатов считается по снимку из WebSocket."""
import time
from types import SimpleNamespace

from conftest import FakeAccount

from fixer.tg.handlers.menu import balance_age_text, build_main_menu
from fixer_helpers import make_fixer
from playerokapi.updater.runner import Runner


def make_runner(poll_profile):
    account = FakeAccount()
    calls = []
    account.get = lambda: calls.append("viewer") or account
    account.get_deals = lambda count=50, after_cursor=None: None
    account.get_my_reviews = lambda count=50, after_cursor=None: None
    account.profile = SimpleNamespace(unread_chats_counter=0)
    runner = Runner(account)
    runner.poll_profile = poll_profile
    return runner, calls


def test_profile_polled_when_online_on():
    runner, calls = make_runner(lambda: True)
    runner._poll_once()
    assert calls == ["viewer"]


def test_no_profile_request_when_online_off_and_unread_from_ws_snapshot():
    runner, calls = make_runner(lambda: False)
    runner._known_chats.update({"a": 2, "b": 0, "c": 1})
    runner._poll_once()
    assert calls == []
    assert runner.account.profile.unread_chats_counter == 2


def test_toggle_is_read_live_each_cycle():
    state = {"online": False}
    runner, calls = make_runner(lambda: state["online"])
    runner._poll_once()
    state["online"] = True
    runner._poll_once()
    assert calls == ["viewer"]


def test_broken_flag_falls_back_to_polling():
    def boom():
        raise RuntimeError
    runner, calls = make_runner(boom)
    runner._poll_once()
    assert calls == ["viewer"]


def test_balance_age_only_without_online():
    fixer = make_fixer()
    fixer.account.balance_updated_at = time.time() - 15 * 60
    assert balance_age_text(fixer) is None  # «вечный онлайн» включён — баланс свежий
    fixer.settings.modules.online = False
    assert balance_age_text(fixer) == "15 мин назад"
    fixer.account.balance_updated_at = time.time() - 3 * 3600 - 5
    assert balance_age_text(fixer) == "3 ч назад"
    fixer.account.balance_updated_at = time.time() - 30
    assert balance_age_text(fixer) is None  # только что обновлён


def test_main_menu_shows_balance_age():
    fixer = make_fixer()
    fixer.settings.modules.online = False
    fixer.account.balance_updated_at = time.time() - 20 * 60
    text, _ = build_main_menu(fixer)
    assert "(🕓 20 мин назад)" in text
