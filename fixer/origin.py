"""Подпись экземпляра: имя хоста и внешний IP.

Telegram не раскрывает, с какого IP опрашивает бота второй экземпляр, поэтому алерты
(дубли бота, «сайт не принял хеш») подписываются данными ЭТОЙ машины: увидев два
уведомления с разными подписями, сразу понятно, что экземпляров два и где какой.

Внешний IP берётся с api.ipify.org (5 с таймаут, кэш на 10 минут); если сервис недоступен —
только имя хоста.
"""
from __future__ import annotations

import asyncio
import contextlib
import socket
import time

_IP_URL = "https://api.ipify.org"
#: Кэш внешнего IP, с.
_IP_CACHE_TTL = 600

_cached_ip: tuple[float, str] | None = None


def host_name() -> str:
    return socket.gethostname() or "?"


def _fetch_public_ip() -> str | None:
    import urllib.request
    with contextlib.suppress(Exception):
        with urllib.request.urlopen(_IP_URL, timeout=5) as resp:
            return resp.read(64).decode("ascii", "replace").strip() or None
    return None


def _origin_line_blocking() -> str:
    global _cached_ip
    if _cached_ip is None or time.time() - _cached_ip[0] >= _IP_CACHE_TTL:
        _cached_ip = (time.time(), _fetch_public_ip() or "IP недоступен")
    return f"{host_name()} · {_cached_ip[1]}"


async def origin_suffix(fixer=None) -> str:
    """«🖥 ubuntu-vm · 5.6.7.8» — хвост для алертов, чтобы видеть машину-отправителя."""
    try:
        line = await asyncio.to_thread(_origin_line_blocking)
    except Exception:
        line = host_name()
    return f"🖥 {line}"
