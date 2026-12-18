"""Сторож токена: алерт при просрочке, повтор-напоминание, «✅ простой N мин», APQ-фолбэк."""
from __future__ import annotations

import asyncio
import time

import pytest

from playerokapi.common.exceptions import RequestSendingError, UnauthorizedError

from fixer import origin
from fixer.token_watchdog import TokenWatchdog, _downtime_text

from fixer_helpers import make_fixer


class RecordingNotifier:
    def __init__(self):
        self.dead = []
        self.restored = []
        self.refreshed = []
        self.warnings = []

    async def notify_token_dead(self, since):
        self.dead.append(since)

    async def notify_token_restored(self, downtime):
        self.restored.append(downtime)

    async def notify_token_refreshed(self):
        self.refreshed.append(True)

    async def notify_warning(self, text):
        self.warnings.append(text)


class DeadAccount:
    """Аккаунт, у которого токен просрочен (продлевать нечего — старая схема)."""

    def __init__(self):
        self.username = "seller"

    def get(self):
        raise UnauthorizedError(cause="token просрочен")

    def refresh_session(self):
        return "not-applicable"


class RefreshableDeadAccount:
    """Токен умер, но продление по refresh-cookie спасает: get() оживает после refresh_session."""

    def __init__(self):
        self.username = "seller"
        self.refresh_calls = 0
        self._dead = True
        self.last_persisted_fallback = None

    def refresh_session(self):
        self.refresh_calls += 1
        self._dead = False
        return "refreshed"

    def get(self):
        if self._dead:
            raise UnauthorizedError(cause="token просрочен")
        return self


class UnrefreshableDeadAccount(DeadAccount):
    """Продление не помогло — Playerok отказал (сессия закрыта)."""

    def refresh_session(self):
        return "session-ended"


class OldSchemeDeadAccount(DeadAccount):
    """Вход по старой схеме — продлевать нечего."""

    def refresh_session(self):
        return "not-applicable"


class LateRefreshAccount:
    """Первое продление неудачно (алерт ушёл), второе — спасает сессию."""

    def __init__(self):
        self.username = "seller"
        self.phase = 0
        self._dead = True
        self.last_persisted_fallback = None

    def refresh_session(self):
        self.phase += 1
        if self.phase == 1:
            return "session-ended"
        self._dead = False
        return "refreshed"

    def get(self):
        if self._dead:
            raise UnauthorizedError(cause="token просрочен")
        return self


class AliveAccount:
    def __init__(self):
        self.username = "seller"
        self.last_persisted_fallback = None

    def get(self):
        return self


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setattr(origin, "_cached_ip", (time.time(), "5.6.7.8"))
    fixer = make_fixer()
    fixer._playerok_connecting = False
    fixer.token_input_mode = set()
    notifier = RecordingNotifier()
    fixer.notifier = notifier
    watchdog = TokenWatchdog(fixer)
    return fixer, notifier, watchdog


def test_network_error_is_not_a_token_problem(env):
    fixer, notifier, watchdog = env

    class NetAccount:
        def get(self):
            raise RequestSendingError("http://x", "timeout")

    fixer.account = NetAccount()
    asyncio.run(watchdog.check(now=1000.0))
    assert notifier.dead == [] and watchdog.dead_since is None


def test_unrefreshable_dead_token_alerts_once_then_reminds(env):
    """Продление не помогло — обычный алерт с напоминаниями по расписанию."""
    fixer, notifier, watchdog = env
    fixer.account = OldSchemeDeadAccount()  # старая схема: продлевать нечем
    asyncio.run(watchdog.check(now=1000.0))
    assert len(notifier.dead) == 1
    assert notifier.refreshed == []
    assert watchdog.dead_since == 1000.0

    # Слишком рано — напоминания нет.
    asyncio.run(watchdog.check(now=1000.0 + 60))
    assert len(notifier.dead) == 1

    # Через 2 часа — напоминает.
    asyncio.run(watchdog.check(now=1000.0 + 2 * 3600 + 1))
    assert len(notifier.dead) == 2


def test_dead_token_is_refreshed_automatically(env):
    """Refresh-cookie спасает: бот даже не ослеп — тихое «🔑 продлён», без алерта."""
    fixer, notifier, watchdog = env
    account = RefreshableDeadAccount()
    fixer.account = account
    asyncio.run(watchdog.check(now=1000.0))
    assert account.refresh_calls == 1
    assert notifier.dead == []
    assert notifier.refreshed == [True]
    assert watchdog.dead_since is None


def test_session_ended_alerts(env):
    fixer, notifier, watchdog = env
    fixer.account = UnrefreshableDeadAccount()
    asyncio.run(watchdog.check(now=1000.0))
    assert len(notifier.dead) == 1
    assert notifier.refreshed == []


def test_late_refresh_reports_restored(env):
    """Первое продление неудачно (алерт ушёл), второе спасает — «✅ Токен жив»."""
    fixer, notifier, watchdog = env
    account = LateRefreshAccount()
    fixer.account = account
    asyncio.run(watchdog.check(now=1000.0))
    assert len(notifier.dead) == 1 and notifier.refreshed == []
    asyncio.run(watchdog.check(now=1000.0 + 60))
    assert notifier.restored == ["1 мин"]
    assert notifier.refreshed == []  # алерт уже был — вместо «продлён» идёт «✅ жив»
    assert watchdog.dead_since is None


def test_recovery_reports_downtime(env):
    fixer, notifier, watchdog = env
    fixer.account = DeadAccount()
    asyncio.run(watchdog.check(now=1000.0))
    fixer.account = AliveAccount()
    asyncio.run(watchdog.check(now=1000.0 + 40 * 60))
    assert notifier.restored == ["40 мин"]
    assert watchdog.dead_since is None
    # Повторное «оживание» не шлёт второе ✅.
    asyncio.run(watchdog.check(now=1000.0 + 41 * 60))
    assert len(notifier.restored) == 1


def test_persisted_fallback_alerts_once_per_operation(env):
    fixer, notifier, watchdog = env
    account = AliveAccount()
    account.last_persisted_fallback = ("items", 900.0)
    fixer.account = account
    asyncio.run(watchdog.check(now=1000.0))
    assert len(notifier.warnings) == 1
    assert "items" in notifier.warnings[0]
    # Тот же фолбэк — повторного алерта нет.
    asyncio.run(watchdog.check(now=1000.0 + 3600))
    assert len(notifier.warnings) == 1
    # Новый фолбэк той же операции раньше суточного окна — молчание.
    account.last_persisted_fallback = ("items", 2000.0)
    asyncio.run(watchdog.check(now=1000.0 + 3700))
    assert len(notifier.warnings) == 1


def test_downtime_text():
    assert _downtime_text(60 * 40) == "40 мин"
    assert _downtime_text(2 * 3600 + 15 * 60) == "2 ч 15 мин"
    assert _downtime_text(3 * 3600) == "3 ч"


def test_offline_state_is_silent(env):
    fixer, notifier, watchdog = env
    fixer.playerok_connected = False
    fixer.account = DeadAccount()
    asyncio.run(watchdog.check())
    assert notifier.dead == [] and watchdog.dead_since is None
