"""Сторож токена Playerok и здоровья API.

Раз в минуту делает лёгкий запрос `viewer` (`Account.get()` — так же авторизуется сам сайт):

* сервер отвечает «не авторизован» (токен просрочен/невалиден) → сначала пробуем продлить
  сессию по refresh-cookie (`Account.refresh_session()` — то же, что делает сайт в браузере):
  получилось — «🔑 Токен продлён автоматически», бот даже не ослеп; нет — админам уходит
  «🔑 Токен просрочен, бот слеп с HH:MM» с кнопкой «🔑 Обновить токен»; пока токен мёртв,
  напоминание повторяется раз в `REMIND_EVERY`. После оживления — однократное
  «✅ Токен жив, простой длился N мин»;
* сетевые ошибки — не про токен: молча ждём следующей проверки (обрывами связи занимается
  playerok_link.py, там же — «⚠️ Playerok недоступен»).

Тот же цикл смотрит APQ-фолбэк (`Account.last_persisted_fallback`): если сайт перестал
принимать хеш persisted-запроса и запрос ушёл полным текстом — раз в сутки приходит
«🟨 …обнови хеши». Так смена хешей на сайте не застаёт врасплох (см. tools/graphql/).
"""
from __future__ import annotations

import asyncio
import contextlib
import datetime
import time

from loguru import logger

from playerokapi.common.exceptions import UnauthorizedError

from .origin import origin_suffix
from .sales_stats import seller_tz

#: Как часто проверять токен (лёгкий запрос viewer), с.
CHECK_EVERY = 60.0
#: Как часто повторять напоминание о мёртвом токене, с.
REMIND_EVERY = 2 * 3600
#: Не чаще этого интервала присылать «сайт не принял хеш» по одной операции, с.
FALLBACK_REPEAT = 24 * 3600


def _downtime_text(seconds: float) -> str:
    """«40 мин», «2 ч 15 мин» — как в _left_text у витрины."""
    minutes = max(1, int(seconds // 60))
    hours, minutes = divmod(minutes, 60)
    if not hours:
        return f"{minutes} мин"
    if not minutes:
        return f"{hours} ч"
    return f"{hours} ч {minutes} мин"


class TokenWatchdog:
    """Слежение за мёртвым токеном и APQ-фолбэками (запускается один раз при старте)."""

    def __init__(self, fixer):
        self.fixer = fixer
        #: Когда токен умер (time.time()) — None, пока жив.
        self.dead_since: float | None = None
        self.last_alert_at: float | None = None
        #: APQ-фолбэк: операция → (время алерта, ts последнего увиденного фолбэка).
        self._fallback_alerted: dict[str, tuple[float, float]] = {}

    async def run(self) -> None:
        while True:
            await asyncio.sleep(CHECK_EVERY)
            try:
                await self.check()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Ошибка проверки токена")

    def _since_text(self) -> str:
        tz = seller_tz(self.fixer.settings)
        return datetime.datetime.now(tz).strftime("%H:%M")

    async def check(self, now: float | None = None) -> None:
        fixer = self.fixer
        account = fixer.account
        if not fixer.playerok_connected or account is None or fixer._playerok_connecting:
            return  # отключены вручную / идёт подключение — об этом скажет playerok_link
        now = time.time() if now is None else now
        try:
            await asyncio.to_thread(account.get)
        except UnauthorizedError as exc:
            await self._on_unauthorized(account, now, exc)
            return
        except Exception:
            # Сеть/сервер — о токене ничего не говорит: состояние не сбрасываем и не усугубляем.
            return
        await self._on_alive(now)
        await self._check_persisted_fallback(account, now)

    async def _on_unauthorized(self, account, now: float, exc: UnauthorizedError) -> None:
        """Токен отвергнут: сначала пробуем продлить сессию по refresh-cookie.

        Продлилось и `viewer` ожил — тихое «🔑 Токен продлён автоматически» (или «✅ …»,
        если алерт уже уходил). Нет — обычный алерт «Токен просрочен».
        """
        status = "not-applicable"
        try:
            status = await asyncio.to_thread(account.refresh_session)
        except Exception:
            logger.exception("Автопродление сессии Playerok упало")
        if status == "refreshed":
            try:
                await asyncio.to_thread(account.get)  # перепроверяем: refresh принял сайт?
            except Exception:
                status = "failed"  # продлили, но токен всё ещё не принимают — алерт
        if status != "refreshed":
            logger.warning("Автопродление не помогло ({}): показываю алерт о токене", status)
            await self._on_dead(now, exc)
            return
        if self.dead_since is None:
            logger.success("Токен Playerok продлён автоматически — бот не ослеп")
            notifier = self.fixer.notifier
            if notifier is None:
                return
            with contextlib.suppress(Exception):
                await notifier.notify_token_refreshed()
            return
        # Алерт уже уходил — обычное «✅ Токен жив».
        await self._on_alive(now)

    async def _on_dead(self, now: float, exc: UnauthorizedError) -> None:
        first = self.dead_since is None
        if first:
            self.dead_since = now
            self.last_alert_at = now
            logger.error("Токен Playerok просрочен ({}) — бот слеп", exc)
        elif now - (self.last_alert_at or now) < REMIND_EVERY:
            return
        else:
            self.last_alert_at = now
            logger.warning("Токен всё ещё просрочен — напоминаю снова")
        notifier = self.fixer.notifier
        if notifier is None:
            return
        try:
            await notifier.notify_token_dead(self._since_text())
        except Exception:
            logger.exception("Не удалось отправить уведомление о мёртвом токене")

    async def _on_alive(self, now: float) -> None:
        if self.dead_since is None:
            return
        downtime = _downtime_text(now - self.dead_since)
        self.dead_since = None
        self.last_alert_at = None
        logger.success("Токен Playerok снова жив (простой: {})", downtime)
        notifier = self.fixer.notifier
        if notifier is None:
            return
        with contextlib.suppress(Exception):
            await notifier.notify_token_restored(downtime)

    async def _check_persisted_fallback(self, account, now: float) -> None:
        """Сайт не принял хеш persisted-запроса — раз в сутки напоминаем про обновление хешей."""
        fallback = getattr(account, "last_persisted_fallback", None)
        if not fallback:
            return
        operation, ts = fallback
        alerted_at, seen_ts = self._fallback_alerted.get(operation, (None, None))
        if ts == seen_ts or (alerted_at is not None and now - alerted_at < FALLBACK_REPEAT):
            return
        self._fallback_alerted[operation] = (now, ts)
        logger.warning("Операция «{}»: сайт не принял хеш persisted-запроса — работает фолбэк", operation)
        notifier = self.fixer.notifier
        if notifier is None:
            return
        with contextlib.suppress(Exception):
            await notifier.notify_warning(self.fixer.l10n(
                "notif_persisted_fallback", operation=operation, origin=await origin_suffix()))
