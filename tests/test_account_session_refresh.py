"""Автопродление сессии Playerok (refresh-cookie) и подхват cookies из Set-Cookie.

Проверяют playerokapi/account.py: разбор Set-Cookie, фолбэк token==refresh, статусы
refresh_session (204 / 401+skip / 401 / 500), ensure_fresh_access перед запросом,
вызов on_cookies_update/on_session_ended и сохранение cookies в main.toml (core).
"""
from __future__ import annotations

import asyncio
import base64
import json
import time

from playerokapi.account import (
    REFRESH_AHEAD,
    Account,
    _auth_set_cookies,
    jwt_claims,
)


def make_jwt(claims: dict) -> str:
    """Фейковый JWT: три base64url-части, подписи нет — jwt_claims её и не проверяет."""
    def b64(obj) -> str:
        return base64.urlsafe_b64encode(json.dumps(obj).encode()).decode().rstrip("=")

    return f"{b64({'alg': 'none'})}.{b64(claims)}.sig"


class FakeHeaders:
    """Заголовки ответа: .get() и .multi_items(), как у curl_cffi."""

    def __init__(self, items: list[tuple[str, str]]):
        self._items = items

    def get(self, key: str, default=None):
        key = key.lower()
        for name, value in self._items:
            if name.lower() == key:
                return value
        return default

    def multi_items(self) -> list[tuple[str, str]]:
        return list(self._items)


class FakeResp:
    def __init__(self, status_code=200, headers=None, text="", payload=None):
        self.status_code = status_code
        self.headers = FakeHeaders(headers or [])
        self.text = text or json.dumps(payload or {})
        self._payload = payload if payload is not None else {}

    def json(self):
        return self._payload


class FakeJar:
    """cookiejar-подобное хранилище с clear(domain, path, name)."""

    def __init__(self):
        self.items: list = []

    def __iter__(self):
        return iter(self.items)

    def clear(self, domain, path, name):
        self.items = [c for c in self.items
                      if not (c.domain == domain and c.path == path and c.name == name)]


class FakeJarCookie:
    def __init__(self, name, domain=".playerok.com", path="/"):
        self.name = name
        self.domain = domain
        self.path = path


class FakeSession:
    def __init__(self, responses: list[FakeResp]):
        self.responses = list(responses)
        self.get_calls = 0
        self.post_calls = 0
        self.cookies = type("CookiesBox", (), {})()
        self.cookies.jar = FakeJar()

    def get(self, url, **kwargs):
        self.get_calls += 1
        return self.responses.pop(0)

    def post(self, url, **kwargs):
        self.post_calls += 1
        return self.responses.pop(0)


def make_account(cookies="token=x", **kwargs) -> Account:
    account = Account(cookies=cookies, backoff_factor=0, **kwargs)
    account.responses = []
    return account


# --- jwt_claims / Set-Cookie --------------------------------------------------

def test_jwt_claims_decodes_payload():
    token = make_jwt({"sid": "s1", "type": "session", "iat": 5, "exp": 15})
    assert jwt_claims(token) == {"sid": "s1", "type": "session", "iat": 5, "exp": 15}
    assert jwt_claims("not-a-jwt") == {}
    assert jwt_claims(None) == {}


def test_auth_set_cookies_parses_and_drops():
    resp = FakeResp(headers=[
        ("Set-Cookie", "token=abc; Path=/; HttpOnly"),
        ("Set-Cookie", "refresh=old; Max-Age=0"),  # Playerok удаляет куку
        ("Set-Cookie", "access="),                 # пустое значение — тоже удаление
        ("Set-Cookie", "other=keep; Path=/"),
    ])
    cookies = _auth_set_cookies(resp)
    assert cookies == {"token": "abc", "refresh": None, "access": None}


# --- _refresh_token ------------------------------------------------------------

def test_refresh_token_prefers_refresh_cookie():
    account = make_account({"token": make_jwt({"sid": "s", "type": "session"}),
                            "refresh": "r-plain"})
    assert account._refresh_token() == "r-plain"


def test_refresh_token_fallback_token_equals_refresh():
    """В новой схеме Playerok token совпадает с refresh — выручает, если скопировали только его."""
    session_jwt = make_jwt({"sid": "s1", "type": "session"})
    account = make_account(f"token={session_jwt}")
    assert account._refresh_token() == session_jwt


def test_refresh_token_none_for_old_scheme():
    """Старый access-JWT (есть type=access, нет sid) продлевать нечем."""
    account = make_account(f"token={make_jwt({'type': 'access', 'exp': 9999999999})}")
    assert account._refresh_token() is None


# --- _absorb_cookies -----------------------------------------------------------

def test_absorb_cookies_rotates_on_newer_iat():
    old_token = make_jwt({"iat": 10})
    new_token = make_jwt({"iat": 20})
    account = make_account(f"token={old_token}")
    resp = FakeResp(headers=[("Set-Cookie", f"token={new_token}; Path=/")])
    assert account._absorb_cookies(resp) is True
    assert account.cookies["token"] == new_token


def test_absorb_cookies_does_not_rollback_to_older():
    """Ответ, ушедший до продления сессии, не должен откатить токен на старый."""
    new_token = make_jwt({"iat": 20})
    stale_token = make_jwt({"iat": 10})
    account = make_account(f"token={new_token}")
    resp = FakeResp(headers=[("Set-Cookie", f"token={stale_token}; Path=/")])
    assert account._absorb_cookies(resp) is False
    assert account.cookies["token"] == new_token


def test_absorb_cookies_removes_dropped():
    account = make_account("token=abc; access=xyz")
    resp = FakeResp(headers=[("Set-Cookie", "access=; Max-Age=0")])
    assert account._absorb_cookies(resp) is True
    assert "access" not in account.cookies


# --- refresh_session ------------------------------------------------------------

def test_refresh_session_204_rotates_and_notifies():
    old_token = make_jwt({"sid": "s1", "type": "session"})
    new_token = make_jwt({"sid": "s1", "type": "session", "iat": 100})
    new_access = make_jwt({"exp": time.time() + 600, "iat": 100})
    account = make_account({"token": old_token})
    updates: list[dict] = []
    account.on_cookies_update = updates.append
    account._post_refresh = lambda refresh: FakeResp(
        204,
        headers=[
            ("Set-Cookie", f"token={new_token}; Path=/"),
            ("Set-Cookie", f"access={new_access}; Path=/"),
            ("Set-Cookie", "refresh=r-new; Path=/"),
            ("Date", "Mon, 15 Dec 2025 12:00:00 GMT"),
            ("X-Auth-Access-Expires-At", str(time.time() + 600)),
        ],
    )
    assert account.refresh_session() == "refreshed"
    assert account.cookies["token"] == new_token
    assert account.cookies["access"] == new_access
    assert account.cookies["refresh"] == "r-new"
    assert account._auth_generation == 1
    assert len(updates) == 1 and updates[0]["token"] == new_token
    # Колбэк не повторяется без новой ротации.
    account._notify_cookies_update()
    assert len(updates) == 1


def test_refresh_session_401_skip_means_old_scheme():
    account = make_account({"token": make_jwt({"sid": "s1", "type": "session"})})
    account._post_refresh = lambda refresh: FakeResp(
        401, headers=[("X-Auth-Refresh", "skip")])
    assert account.refresh_session() == "no-refresh-session"
    # Дальше не дёргаем sapi вообще.
    assert account.ensure_fresh_access() is False


def test_refresh_session_401_means_session_ended():
    ended: list[bool] = []
    account = make_account({"token": make_jwt({"sid": "s1", "type": "session"})})
    account.on_session_ended = lambda: ended.append(True)

    def fail(refresh):
        fail.calls += 1
        return FakeResp(401)

    fail.calls = 0
    account._post_refresh = fail  # 401 без skip — переспрашиваем, потом «сессия закрыта»
    assert account.refresh_session() == "session-ended"
    assert fail.calls == 2
    assert ended == [True]


def test_refresh_session_500_is_failed_with_cooldown():
    account = make_account({"token": make_jwt({"sid": "s1", "type": "session"})})
    account._post_refresh = lambda refresh: FakeResp(500)
    assert account.refresh_session() == "failed"
    # Кулдаун: вторая попытка сразу — снова failed, HTTP не дёргаем.
    assert account.refresh_session() == "failed"


def test_refresh_session_generation_guard():
    account = make_account({"token": make_jwt({"sid": "s1", "type": "session"})})
    account._auth_generation = 7
    assert account.refresh_session(generation=6) == "refreshed"  # уже продлили без нас


# --- ensure_fresh_access / request ----------------------------------------------

def test_ensure_fresh_access_refreshes_expired():
    old_token = make_jwt({"sid": "s1", "type": "session"})
    new_access = make_jwt({"exp": time.time() + 600, "iat": 100})
    new_token = make_jwt({"sid": "s1", "type": "session", "iat": 100})
    account = make_account({"token": old_token, "access": make_jwt({"exp": time.time() - 5})})
    calls: list[str] = []
    account._post_refresh = lambda refresh: (calls.append(refresh), FakeResp(
        204,
        headers=[
            ("Set-Cookie", f"token={new_token}; Path=/"),
            ("Set-Cookie", f"access={new_access}; Path=/"),
            ("Set-Cookie", "refresh=r-new; Path=/"),
            ("Date", "Mon, 15 Dec 2025 12:00:00 GMT"),
            ("X-Auth-Access-Expires-At", str(time.time() + 600)),
        ],
    ))[1]
    assert account.ensure_fresh_access() is True
    assert calls and account.cookies["access"] == new_access


def test_ensure_fresh_access_skips_when_fresh():
    account = make_account({"token": make_jwt({"sid": "s1", "type": "session"}),
                            "refresh": "r1",
                            "access": make_jwt({"exp": time.time() + REFRESH_AHEAD * 10})})
    account._post_refresh = lambda refresh: (_ for _ in ()).throw(AssertionError("не должен дёргать"))
    assert account.ensure_fresh_access() is False


def test_request_rotates_cookies_and_calls_callback():
    """Обычный ответ GraphQL с Set-Cookie: cookies ротируются, колбэк зовётся, jar чистится."""
    new_token = make_jwt({"iat": 50})
    updates: list[dict] = []
    account = make_account("token=x", on_cookies_update=updates.append)
    account._session = FakeSession([FakeResp(
        200,
        headers=[("Set-Cookie", f"token={new_token}; Path=/")],
        payload={"data": {"viewer": {"id": "u1"}}},
    )])
    account._session.cookies.jar.items = [FakeJarCookie("token"), FakeJarCookie("__ddg5_")]
    response = account.request("get", payload={"operationName": "viewer"})
    assert response.json()["data"]["viewer"]["id"] == "u1"
    assert account.cookies["token"] == new_token
    assert updates and updates[0]["token"] == new_token
    # token/access/refresh из jar убраны (не шлются дублями), служебные cookies остались.
    assert [c.name for c in account._session.cookies.jar.items] == ["__ddg5_"]


def test_request_refreshes_expired_access_before_sending():
    """Перед запросом с истёкшим access сессия продлевается (как сайт)."""
    new_access = make_jwt({"exp": time.time() + 600, "iat": 100})
    account = make_account({
        "token": make_jwt({"sid": "s1", "type": "session"}),
        "access": make_jwt({"exp": time.time() - 5}),
    })
    refresh_calls: list[str] = []
    account._post_refresh = lambda refresh: (refresh_calls.append(refresh), FakeResp(
        204,
        headers=[
            ("Set-Cookie", f"access={new_access}; Path=/"),
            ("Date", "Mon, 15 Dec 2025 12:00:00 GMT"),
            ("X-Auth-Access-Expires-At", str(time.time() + 600)),
        ],
    ))[1]
    account._session = FakeSession([FakeResp(200, payload={"data": {"viewer": {"id": "u1"}}})])
    account.request("get", payload={"operationName": "viewer"})
    assert refresh_calls  # продление случилось до самого запроса
    assert account.cookies["access"] == new_access


# --- core: сохранение обновлённых cookies ---------------------------------------

def test_core_saves_rotated_cookies(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    from fixer import core
    from fixer_helpers import make_settings

    saved: list = []
    monkeypatch.setattr(core, "save_main_settings", lambda settings, path=None: saved.append(path))
    fixer = core.Fixer(make_settings(), offline=True)
    assert fixer.settings.playerok.cookies == "token=abc; __ddg5_=x"

    fixer._on_playerok_cookies_changed({"token": "new", "refresh": "r1", "__ddg5_": "x"})
    assert fixer.settings.playerok.cookies == "token=new; refresh=r1; __ddg5_=x"
    fixer._cookies_save_pool.shutdown(wait=True)
    assert saved  # main.toml записан в фоне

    # Без изменений колбэк ничего не делает.
    saved.clear()
    fixer._on_playerok_cookies_changed({"token": "new", "refresh": "r1", "__ddg5_": "x"})
    fixer._cookies_save_pool.shutdown(wait=True)
    assert not saved
