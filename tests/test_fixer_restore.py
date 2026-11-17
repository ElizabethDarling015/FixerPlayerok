"""`./fixer.sh --restore` → `python -m fixer.restore`: настройки из бэкапа без мастера первой настройки."""
from __future__ import annotations

import base64
import json
import os
import time

import pytest

from fixer import backup, restore
from fixer.settings import load_autodelivery_config, load_main_settings
from test_fixer_backup import make_bot_dir


def jwt(exp: float) -> str:
    def part(obj):
        return base64.urlsafe_b64encode(json.dumps(obj).encode()).decode().rstrip("=")
    return f"{part({'alg': 'HS256'})}.{part({'exp': int(exp)})}.sig"


def main_toml(token: str) -> str:
    return f'''language = "ru"

[playerok]
cookies = "token={token}; __ddg5_=x"

[telegram]
token = "111:AAA"
admin_ids = [42]

[modules]
digest = false
online = false
'''


@pytest.fixture
def archive(tmp_path, monkeypatch):
    """Бэкап со «старой машины» (свежий token) и пустая папка «новой машины» (cwd)."""
    def make(token=None):
        src = tmp_path / "old"
        src.mkdir()
        make_bot_dir(src, main=main_toml(token or jwt(time.time() + 3600)))
        monkeypatch.chdir(src)
        data = backup.build_backup(username="Bez Limit")
        path = tmp_path / "fixer-backup.zip"
        path.write_bytes(data)
        new = tmp_path / "new"
        new.mkdir()
        monkeypatch.chdir(new)
        return path, new
    return make


@pytest.fixture
def no_tty(monkeypatch):
    monkeypatch.setattr(restore, "_interactive", lambda: False)


def test_fresh_machine_restored_without_wizard(archive, no_tty):
    path, new = archive()
    assert restore.main([str(path)]) == 0
    settings = load_main_settings()
    assert settings.telegram.token == "111:AAA" and settings.telegram.admin_ids == [42]
    assert settings.modules.online is False and settings.modules.digest is False
    stock = next(iter(load_autodelivery_config().stocks.values()))
    assert open(stock.file, encoding="utf-8").read() == "KEY-1\nKEY-2\n"
    assert (new / "storage" / "withdrawal.json").exists()
    assert (new / "storage" / "logs").is_dir()
    assert not (new / "storage" / "backups").exists()  # страховать нечего — бот новый
    assert backup.pop_applied_mark()["account"] == "Bez Limit"  # «✅ Бэкап применён» при старте


def test_bad_archive_writes_nothing(tmp_path, monkeypatch, no_tty):
    monkeypatch.chdir(tmp_path)
    bad = tmp_path / "x.zip"
    bad.write_bytes(b"not a zip")
    assert restore.main([str(bad)]) == 1
    assert restore.main([str(tmp_path / "missing.zip")]) == 1
    assert not (tmp_path / "configs").exists()


def test_newer_backup_version_rejected(archive, no_tty, monkeypatch):
    path, new = archive()
    monkeypatch.setattr(backup, "VERSION", 0)
    assert restore.main([str(path)]) == 1
    assert not (new / "configs").exists()


def test_existing_bot_needs_yes_without_tty(archive, no_tty):
    path, new = archive()
    (new / "configs").mkdir()
    (new / "configs" / "main.toml").write_text(main_toml(jwt(time.time() + 3600)).replace("111:AAA", "222:BBB"),
                                               encoding="utf-8")
    assert restore.main([str(path)]) == 1
    assert load_main_settings().telegram.token == "222:BBB"  # не тронуто
    assert restore.main([str(path), "--yes"]) == 0
    assert load_main_settings().telegram.token == "111:AAA"
    assert len(os.listdir(new / "storage" / "backups")) == 1  # страховочная копия прежних


def test_existing_bot_declined_interactively(archive, monkeypatch):
    path, new = archive()
    (new / "configs").mkdir()
    (new / "configs" / "main.toml").write_text(main_toml("t"), encoding="utf-8")
    monkeypatch.setattr(restore, "_interactive", lambda: True)
    monkeypatch.setattr(restore.Confirm, "ask", lambda *a, **k: False)
    assert restore.main([str(path)]) == 1
    assert 'token=t;' in (new / "configs" / "main.toml").read_text(encoding="utf-8")


def test_expired_token_asks_only_cookies(archive, monkeypatch):
    path, new = archive(token=jwt(time.time() - 60))
    fresh = jwt(time.time() + 3600)
    monkeypatch.setattr(restore, "_interactive", lambda: True)
    monkeypatch.setattr(restore.Prompt, "ask", lambda *a, **k: fresh)
    assert restore.main([str(path)]) == 0
    settings = load_main_settings()
    assert settings.playerok.cookies == f"token={fresh}"
    assert settings.telegram.token == "111:AAA" and settings.modules.online is False  # остальное из бэкапа


def test_expired_token_kept_when_enter(archive, monkeypatch):
    old = jwt(time.time() - 60)
    path, new = archive(token=old)
    monkeypatch.setattr(restore, "_interactive", lambda: True)
    monkeypatch.setattr(restore.Prompt, "ask", lambda *a, **k: "")
    assert restore.main([str(path)]) == 0
    assert old in load_main_settings().playerok.cookies


def test_expired_token_without_tty_does_not_hang(archive, no_tty):
    path, _ = archive(token=jwt(time.time() - 60))
    assert restore.main([str(path)]) == 0
