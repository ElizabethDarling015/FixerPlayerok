"""Восстановление из бэкапа при установке: ``./fixer.sh --restore fixer-backup_….zip``.

Тот же архив и тот же код, что «📥 Импорт» в Telegram (`fixer/backup.py`): архив целиком
проверяется до записи, бэкап от более новой версии бота отклоняется, пути складов приводятся
к этой машине. Мастер первой настройки не нужен — cookies, токен Telegram, админы, модули и
язык берутся из архива. Если token Playerok в архиве просрочен или повреждён, спрашиваются
только новые cookies.

Запуск напрямую (обычно его делает fixer.sh после установки зависимостей):
    .venv/bin/python -m fixer.restore путь/к/fixer-backup_….zip [--yes]
"""
from __future__ import annotations

import argparse
import os
import sys

from rich.console import Console
from rich.prompt import Confirm, Prompt

from . import backup
from .first_setup import check_token, normalize_cookies
from .settings import MAIN_CONFIG, STORAGE_DIR, ConfigError, load_main_settings, save_main_settings

console = Console()


def _interactive() -> bool:
    return sys.stdin.isatty()


def _ask_fresh_cookies() -> str | None:
    """Новые cookies (как в мастере первой настройки); `None` — оставить как есть."""
    console.print("[grey50]Cookies: браузер → DevTools (F12) → Network → любой запрос к playerok.com → "
                  "заголовок Cookie. Можно вставить и просто значение token (eyJ...).[/]")
    while True:
        raw = Prompt.ask("[bold]Свежие cookies или token[/] (Enter — оставить из бэкапа)",
                         default="", show_default=False)
        if not raw.strip():
            return None
        cookies = normalize_cookies(raw)
        if cookies is None:
            console.print("[red]Не похоже на cookies или token — попробуйте ещё раз.[/]")
            continue
        warning = check_token(cookies)
        if warning is None:
            return cookies
        console.print(f"[yellow]⚠ {warning}[/]")
        if Confirm.ask("Использовать этот token всё равно?", default=False):
            return cookies


def restore(path: str, *, assume_yes: bool = False) -> int:
    """Применяет архив. Возвращает код выхода: 0 — успех."""
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError as exc:
        console.print(f"[red]❌ Не удалось открыть {path}: {exc.strerror or exc}[/]")
        return 1
    try:
        plan = backup.read_backup(data)
    except backup.BackupError as exc:
        console.print(f"[red]❌ Архив не принят: {exc}[/]")
        return 1

    info = backup.describe(plan.manifest)
    console.print(f"Бэкап от [bold]{info.get('created_at') or '?'}[/], аккаунт "
                  f"[bold]{info.get('account') or '?'}[/], складов: [bold]{info.get('stocks', 0)}[/].")

    current = None
    if os.path.isfile(MAIN_CONFIG):
        if not assume_yes:
            if not _interactive():
                console.print("[red]❌ Бот здесь уже настроен (configs/main.toml есть). "
                              "Чтобы заменить настройки бэкапом, добавьте --yes.[/]")
                return 1
            if not Confirm.ask("Бот здесь уже настроен. Заменить настройки бэкапом?", default=False):
                console.print("Отменено — ничего не изменено.")
                return 1
        try:
            current = load_main_settings(MAIN_CONFIG)
        except ConfigError:
            current = None
        username = info.get("account")
        safety = backup.safety_copy(username)
        console.print(f"Текущие настройки сохранены: [bold]{safety}[/]")

    os.makedirs(os.path.join(STORAGE_DIR, "stock"), exist_ok=True)
    os.makedirs(os.path.join(STORAGE_DIR, "logs"), exist_ok=True)
    result = backup.apply_backup(plan, current)
    backup.write_applied_mark(result)
    console.print(f"[green]✅ Бэкап применён.[/] Складов автовыдачи восстановлено: [bold]{result['stocks']}[/].")

    settings = load_main_settings(MAIN_CONFIG)
    warning = check_token(settings.playerok.cookies)
    if warning is not None:
        console.print(f"[yellow]⚠ Cookies из бэкапа: {warning}.[/]")
        fresh = _ask_fresh_cookies() if _interactive() else None
        if fresh is not None:
            settings.playerok.cookies = fresh
            save_main_settings(settings, MAIN_CONFIG)
            console.print("[green]Cookies обновлены.[/]")
        else:
            console.print("[yellow]Оставлены cookies из бэкапа — бот запустится без Playerok (офлайн), "
                          "Telegram-панель будет работать. Свежие cookies впишите в configs/main.toml "
                          "(секция \\[playerok], cookies = \"…\") и перезапустите бота.[/]")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m fixer.restore",
                                     description="Восстановить настройки Fixer из бэкапа (.zip).")
    parser.add_argument("archive", help="путь к fixer-backup_….zip")
    parser.add_argument("--yes", action="store_true", help="не спрашивать подтверждение замены настроек")
    args = parser.parse_args(argv)
    try:
        return restore(args.archive, assume_yes=args.yes)
    except (KeyboardInterrupt, EOFError):
        console.print("\nПрервано.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
