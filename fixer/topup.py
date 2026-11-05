"""Пополнение баланса Playerok: платёж, ссылки на оплату, проверка зачисления.

Путь — как на сайте (по HAR страницы «Пополнить»):

1. способы и лимиты — `Account.get_deposit_providers()` (каждый раз свежие: шлюзы и комиссии
   у Playerok меняются);
2. `Account.create_payment_url(сумма, способ)` — ссылка на страницу оплаты платёжного шлюза;
3. оплату подтверждаете вы сами — в приложении банка или на странице оплаты;
4. зачисление — транзакция `DEPOSIT` в статусе `CONFIRMED`.

Ссылка Playerok работает с любым шлюзом. Дополнительно для шлюза Tome (`payment.tome.ge`,
сейчас у СБП) бот читает со страницы оплаты ссылку СБП `qr.nspk.ru` (на телефоне она сразу
открывает приложение банка), сумму к оплате вместе с комиссией шлюза и ID транзакции.
Сменится шлюз — этих подробностей не будет, останется обычная ссылка.
"""
from __future__ import annotations

import json
import re
import time
import urllib.request
from dataclasses import dataclass, field
from urllib.parse import urlparse

from loguru import logger

from .sales_stats import _parse_dt

_TOME_HOST = "payment.tome.ge"
_TOME_ID = re.compile(r"^/([0-9a-z]{10,40})(?:/|$)")
_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
#: Ссылки СБП, которые можно смело давать кнопкой (откроют приложение банка).
_SBP_LINK = re.compile(r"^https://qr\.nspk\.ru/[A-Za-z0-9]+$")
GATEWAY_TIMEOUT = 10


@dataclass
class Payment:
    """Созданный платёж на пополнение."""

    amount: int
    provider_id: str
    provider_name: str
    url: str
    created: float = field(default_factory=time.time)
    #: Ссылка СБП `qr.nspk.ru` — открыть приложение банка (если шлюз её отдал).
    bank_url: str | None = None
    #: Сумма к оплате вместе с комиссией шлюза, ₽ (если шлюз её отдал).
    to_pay: float | None = None
    #: ID транзакции Playerok (если шлюз его отдал) — по нему проверяется зачисление.
    transaction_id: str | None = None


def _fetch_json(url: str) -> dict:
    request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=GATEWAY_TIMEOUT) as response:  # noqa: S310 — только https шлюза
        return json.loads(response.read().decode("utf-8"))


def gateway_details(payment: Payment, fetch=_fetch_json) -> Payment:
    """Дополняет платёж подробностями со страницы шлюза Tome. Любая ошибка — платёж как есть."""
    parsed = urlparse(payment.url)
    if parsed.scheme != "https" or parsed.netloc != _TOME_HOST:
        return payment
    match = _TOME_ID.match(parsed.path)
    if not match:
        return payment
    try:
        data = fetch(f"https://{_TOME_HOST}/api/payments/{match.group(1)}")
    except Exception as exc:
        logger.info("[пополнение] Страница шлюза не прочиталась ({}) — только обычная ссылка", exc)
        return payment
    confirmation = data.get("confirmation") or {}
    submit = str(confirmation.get("submit_url") or "")
    if _SBP_LINK.match(submit):
        payment.bank_url = submit
    try:
        payment.to_pay = float((data.get("amount") or {}).get("value"))
    except (TypeError, ValueError):
        pass
    order = str((data.get("metadata") or {}).get("orderId") or "")
    found = _UUID.search(order) or _UUID.search(str(confirmation.get("return_url") or ""))
    if found:
        payment.transaction_id = found.group(0)
    return payment


def deposit_status(account, payment: Payment) -> str | None:
    """Статус зачисления: ``CONFIRMED`` / ``FAILED`` / ``ROLLED_BACK`` / ``PENDING``… или None.

    По ID транзакции, если он известен; иначе — свежее пополнение на ту же сумму в списке
    транзакций (созданное не раньше платежа). Синхронно — звать из потока."""
    if payment.transaction_id:
        tx = account.get_transaction(payment.transaction_id)
        return getattr(getattr(tx, "status", None), "name", None) if tx is not None else None
    page = account.get_transactions(10, None, {"operation": ["DEPOSIT"]})
    for tx in getattr(page, "transactions", None) or []:
        created = _parse_dt(getattr(tx, "created_at", None))
        if created is None or created.timestamp() < payment.created - 120:
            continue
        if int(getattr(tx, "value", 0) or 0) == payment.amount:
            payment.transaction_id = tx.id
            return getattr(getattr(tx, "status", None), "name", None)
    return None
