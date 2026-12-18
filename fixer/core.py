"""
Ядро FixerPlayerok — класс `Fixer`.

Связывает синхронную библиотеку `playerokapi` (curl_cffi + потоки) с asyncio-миром aiogram:

- `Runner.listen()` крутится в фоновом потоке и пересылает события в `asyncio.Queue`
  через `loop.call_soon_threadsafe` (см. `_runner_thread_loop`);
- потребитель очереди (`_consume_events`) раздаёт события модулям и уведомлениям;
- все вызовы синхронного `Account` из асинхронного кода — через `asyncio.to_thread`.
"""
from __future__ import annotations

import asyncio
import contextlib
import json
import os
import signal
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING

from loguru import logger

from playerokapi.account import Account
from playerokapi.autodelivery import AutoDeliveryManager
from playerokapi.common.exceptions import RequestSendingError
from playerokapi.plugins import PluginManager
from playerokapi.updater.runner import Runner

from . import stocks
from .localization import L10n
from .settings import (
    AUTODELIVERY_CONFIG,
    AUTORESPONSE_CONFIG,
    BLACKLIST_CONFIG,
    MAIN_CONFIG,
    MainSettings,
    load_autodelivery_config,
    load_autoresponse_config,
    load_blacklist_config,
    save_blacklist_config,
    save_main_settings,
)

if TYPE_CHECKING:
    from aiogram import Bot, Dispatcher
    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

    from .modules.base import BaseModule
    from .tg.notifications import Notifier


class _ToggleableAutoDelivery(AutoDeliveryManager):
    """Автовыдача Fixer: склады из autodelivery.toml, лот сделки узнаётся по привязке
    (см. autodelivery_binding.py), при выключенном модуле товар не выдаётся."""

    def __init__(self, fixer: "Fixer", **kwargs):
        super().__init__(**kwargs)
        self._fixer = fixer

    def resolve_stock(self, deal) -> str | None:
        if not self._fixer.settings.modules.autodelivery:
            return None
        match = self._fixer.resolve_delivery(deal)
        if match is None:
            return None
        if not match.exact:
            # Похоже на привязанный лот, но другая карточка — не выдаём, сообщаем.
            logger.warning("Лот {!r} похож на привязанный к складу {!r}, но это другая карточка — "
                           "товар не выдан", getattr(getattr(deal, "item", None), "name", None), match.stock)
            self.note_result(getattr(deal, "id", None), "twin")
            return None
        return match.stock if match.stock in self.stock_paths else None

    def reserve(self, item_name: str) -> str | None:
        if not self._fixer.settings.modules.autodelivery:
            logger.info("Авто-выдача выключена — склад {!r} не выдаётся автоматически", item_name)
            return None
        return super().reserve(item_name)


class Fixer:
    """Собирает и запускает все части бота: Account, Runner, модули, Telegram."""

    def __init__(self, settings: MainSettings, cli_proxy: str | None = None, offline: bool = False):
        self.settings = settings
        self.l10n = L10n(settings.language)
        self.started_at = time.time()

        # Прокси, выбранный флагом --proxyN при запуске (см. main.py) — разовый оверрайд
        # только на этот процесс, ТОЛЬКО для Telegram-сессии бота (см.
        # _resolve_telegram_proxy_url). Playerok его не видит и продолжает подключаться
        # как настроено отдельно — обычно напрямую, домашним IP.
        self._cli_proxy = cli_proxy

        # Оффлайн-режим (флаг --offline): только Telegram-панель, без Playerok API.
        # Это свойство ЭТОГО запуска, а не настройка — в main.toml оно не пишется,
        # поэтому тестовый запуск с --offline не может «прилипнуть» к следующим запускам.
        self.offline = offline

        self.account: Account | None = None
        self.runner: Runner | None = None
        self.plugin_manager = PluginManager()
        self.autodelivery_manager: AutoDeliveryManager | None = None

        self.autoresponse_config = load_autoresponse_config(AUTORESPONSE_CONFIG)
        self.autodelivery_config = load_autodelivery_config(AUTODELIVERY_CONFIG)
        #: Привязка лота к складу по сделке (deal_id -> Match | None), см. resolve_delivery.
        self._delivery_matches: dict = {}
        #: Склады, о которых уже предупредили «осталось мало» (сброс — когда остаток снова > порога).
        self.stock_low_warned: set[str] = set()
        #: Прерванные выдачи, о которых уже сообщили в этом запуске.
        self._interrupted_notified: set[str] = set()
        self.blacklist_config = load_blacklist_config(BLACKLIST_CONFIG)

        self.modules: list[BaseModule] = []
        self.bot: Bot | None = None
        self.dispatcher: Dispatcher | None = None
        self.notifier: Notifier | None = None

        # «⏳ Сделки в работе»: список и число для кнопки главного меню (см. deals_in_work.py)
        from .deals_in_work import DealsInWork
        self.deals_in_work = DealsInWork()
        self._deals_in_work_task: asyncio.Task | None = None

        # «⬆️ Автоподнятие» отмеченных премиум-лотов (см. autoraise.py)
        from .autoraise import AutoRaise
        self.autoraise = AutoRaise(self)
        self._autoraise_task: asyncio.Task | None = None

        self.loop: asyncio.AbstractEventLoop | None = None
        self.event_queue: asyncio.Queue | None = None
        self._stop_event: asyncio.Event | None = None
        self._tasks: list[asyncio.Task] = []
        self._runner_thread: threading.Thread | None = None

        # Флаг состояния подключения к Playerok API
        self._playerok_connected: bool = False
        self._playerok_connecting: bool = False
        self._plugins_loaded: bool = False
        self._consume_task: asyncio.Task | None = None

        # Фоновое подключение к Playerok и слежение за обрывами (см. playerok_link.py)
        from .playerok_link import PlayerokLink
        self.playerok_link = PlayerokLink(self)

        # Сторож токена: алерт «🔑 Токен просрочен» и «сайт не принял хеш» (см. token_watchdog.py)
        from .token_watchdog import TokenWatchdog
        self.token_watchdog = TokenWatchdog(self)
        #: Чаты, где активен режим ввода токена (см. tg/handlers/token_update.py)
        self.token_input_mode: set[int] = set()
        #: Сообщение флоу ввода токена в каждом чате — все стадии меняют его на месте
        self.token_input_msg: dict[int, object] = {}
        #: Собранные части cookies в каждом чате: большие cookies Telegram режет на сообщения
        self.token_input_parts: dict[int, list[str]] = {}
        #: Однопоточный пул для записи обновлённых cookies в main.toml: Playerok ротирует их
        #: на каждом ответе — сохраняем в фоне, один поток гарантирует порядок записи.
        self._cookies_save_pool: ThreadPoolExecutor | None = None

        #: Выставляется `request_restart()`: после остановки main.py перезапустит процесс.
        self.restart_requested = False

        # Путь к файлу с сохранённым уведомлением о выключении
        self.SHUTDOWN_MSG_FILE = os.path.join("storage", "shutdown_message.json")

    # ------------------------------------------------------------------
    # Вспомогательное
    # ------------------------------------------------------------------

    @property
    def uptime(self) -> str:
        """Аптайм в виде `1д 02:03:04`."""
        seconds = int(time.time() - self.started_at)
        days, rest = divmod(seconds, 86400)
        hours, rest = divmod(rest, 3600)
        minutes, secs = divmod(rest, 60)
        prefix = f"{days}д " if days else ""
        return f"{prefix}{hours:02d}:{minutes:02d}:{secs:02d}"

    @property
    def playerok_connected(self) -> bool:
        """Подключен ли бот к Playerok API в данный момент."""
        return self._playerok_connected

    def spawn(self, coro) -> asyncio.Task:
        """Запускает фоновую asyncio-задачу под управлением Fixer (отменится при остановке)."""
        task = asyncio.get_running_loop().create_task(coro)
        self._tasks.append(task)
        return task

    def _start_autoraise(self) -> None:
        """Цикл автоподнятия (один на процесс; сам ждёт подключения и включения модуля)."""
        task = self._autoraise_task
        if task is None or task.done():
            self._autoraise_task = self.spawn(self.autoraise.run())

    def _start_deals_in_work(self) -> None:
        """Сверка «Сделок в работе» с Playerok: сразу и затем раз в 10 минут."""
        task = self._deals_in_work_task
        if task is None or task.done():
            self._deals_in_work_task = self.spawn(self.deals_in_work.run(self))
        else:
            # Переподключение: цикл уже идёт — сверяемся сейчас, не дожидаясь 10 минут.
            self.spawn(self.deals_in_work.resync(self))

    def request_shutdown(self) -> None:
        """Просит Fixer остановиться (безопасно вызывать из хендлеров aiogram)."""
        if self._stop_event is not None:
            self._stop_event.set()

    def request_restart(self) -> None:
        """Просит Fixer перезапуститься: мягкая остановка, затем main.py перезапустит процесс."""
        self.restart_requested = True
        self.request_shutdown()

    def is_blacklisted(self, username: str | None, user_id: str | None = None) -> bool:
        """Покупатель в чёрном списке — по нику или по ID (ID запоминается при первой встрече,
        чтобы смена ника не помогала обойти список)."""
        if not self.blacklist_config.contains(username, user_id):
            return False
        if self.blacklist_config.remember_id(username, user_id):
            try:
                save_blacklist_config(self.blacklist_config)
            except Exception as exc:
                logger.warning("Не удалось сохранить ID покупателя из ЧС: {}", exc)
        return True

    def _build_autodelivery_manager(self) -> "_ToggleableAutoDelivery":
        manager = _ToggleableAutoDelivery(
            self,
            delivery_text_template=self.settings.autodelivery.delivery_text,
            ledger_path=self.settings.autodelivery.ledger_file,
        )
        self.autodelivery_manager = manager
        self.apply_autodelivery_config()
        return manager

    def apply_autodelivery_config(self) -> None:
        """Синхронизирует склады `AutoDeliveryManager` с текущим `autodelivery_config`."""
        stocks.apply(self)

    def save_autodelivery(self) -> None:
        """Сохраняет autodelivery.toml и применяет его."""
        stocks.save(self)

    def resolve_delivery(self, deal, fetch: bool = True):
        """Привязка лота сделки к складу (см. `stocks.resolve_delivery`)."""
        return stocks.resolve_delivery(self, deal, fetch=fetch)

    async def _notify_interrupted_deliveries(self) -> None:
        """Выдачи, прерванные в прошлом запуске (журнал «reserved»), и нерешённые «под вопросом»
        («doubtful») — уведомление каждой."""
        await asyncio.sleep(3)
        manager = self.autodelivery_manager
        ledger = getattr(manager, "ledger", None)
        if ledger is None or self.notifier is None:
            return
        try:
            stuck = [(d, n, None) for d, n in await asyncio.to_thread(ledger.deals_in_state, "reserved")]
            stuck += [(d, n, "в прошлом запуске") for d, n in
                      await asyncio.to_thread(ledger.deals_in_state, "doubtful")]
        except Exception:
            logger.exception("Не удалось прочитать журнал выдач")
            return
        for deal_id, item_name, error in stuck:
            if deal_id in self._interrupted_notified:
                continue
            self._interrupted_notified.add(deal_id)
            try:
                await self.notifier.notify_delivery_interrupted(deal_id, item_name, error=error)
            except Exception:
                logger.exception("Не удалось уведомить о прерванной выдаче {}", deal_id)

    # ------------------------------------------------------------------
    # Выбор прокси
    # ------------------------------------------------------------------

    def _resolve_playerok_proxy_url(self) -> str | None:
        """
        Прокси для Account/Runner (Playerok). CLI-флаг --proxyN сюда НЕ попадает —
        он предназначен для Telegram-сессии (см. _resolve_telegram_proxy_url), чтобы
        можно было поднять управляющую панель через прокси, пока Playerok продолжает
        идти как настроено отдельно (обычно — напрямую, домашним IP, см. первый
        абзац proxy_store.py: это разные цели, один и тот же IP может быть рабочим
        для одной и уже забаненным на другой).

        Порядок приоритета:
        1. Прокси, отмеченный «активным для Playerok» через Telegram-меню Настройки -> Прокси;
        2. Статический `proxy` из config.toml (обратная совместимость со старым
           способом настройки, если новую систему ещё не трогали).
        """
        from . import proxy_store
        from .proxy_tools import build_proxy_url
        active = proxy_store.get_active_proxy("playerok")
        if active:
            return build_proxy_url(active)
        return self.settings.playerok.proxy

    def _resolve_telegram_proxy_url(self) -> str | None:
        """
        Прокси для Telegram-сессии бота (aiogram).

        Порядок приоритета:
        1. Флаг --proxyN командной строки (разово, только этот процесс) — основной
           сценарий его существования: поднять Telegram-панель, когда обычный путь
           наружу (VPN/sing-box) недоступен;
        2. Прокси, отмеченный «активным для Telegram» через Telegram-меню Настройки -> Прокси;
        3. Ничего — прямое подключение (обычный режим, когда VPN/sing-box работает).
        """
        if self._cli_proxy is not None:
            return self._cli_proxy
        from . import proxy_store
        from .proxy_tools import build_proxy_url
        active = proxy_store.get_active_proxy("telegram")
        if active:
            return build_proxy_url(active)
        return None

    # ------------------------------------------------------------------
    # Cookies сессии Playerok (автопродление — см. playerokapi/account.py)
    # ------------------------------------------------------------------

    def _account_callbacks(self) -> dict:
        """Колбэки сессии для `Account`: сохранение обновлённых cookies и сигнал о её конце."""
        return {
            "on_cookies_update": self._on_playerok_cookies_changed,
            "on_session_ended": self._on_playerok_session_ended,
        }

    def _on_playerok_cookies_changed(self, cookies: dict) -> None:
        """Playerok выдал новые cookies сессии (ротация на ответе / автопродление).

        Обновляет `settings.playerok.cookies` и дописывает main.toml в фоновом
        однопоточном пуле: после перезапуска бот стартует с живой сессией, а не
        с той, что давно ротировалась. Вызывается из потока запроса — не блокируем.
        """
        try:
            header = "; ".join(f"{k}={v}" for k, v in cookies.items())
            if header == self.settings.playerok.cookies:
                return
            self.settings.playerok.cookies = header
            logger.info("Playerok выдал новые cookies сессии — сохраняю в main.toml")
            if self._cookies_save_pool is None:
                self._cookies_save_pool = ThreadPoolExecutor(max_workers=1,
                                                             thread_name_prefix="fixer-cookies")
            self._cookies_save_pool.submit(self._save_cookies_task)
        except Exception:
            logger.exception("Не удалось обработать обновлённые cookies Playerok")

    def _save_cookies_task(self) -> None:
        try:
            save_main_settings(self.settings, MAIN_CONFIG)
        except Exception:
            logger.exception("Не удалось сохранить main.toml с обновлёнными cookies")

    def _on_playerok_session_ended(self) -> None:
        """Playerok отказал в продлении сессии (например, из аккаунта вышли в браузере).

        Сами cookies ещё могут приниматься до конца своего срока — алерт «Токен просрочен»
        придёт от сторожа, когда токен реально перестанет работать.
        """
        logger.warning("Playerok отказал в продлении сессии — сессия закрыта на стороне сайта")

    # ------------------------------------------------------------------
    # Управление подключением к Playerok API
    # ------------------------------------------------------------------

    async def connect_playerok(self, attempts: int = 3) -> dict:
        """
        Подключается к Playerok API: кнопка в TG-панели (3 попытки через 10 с) или фоновое
        подключение из `PlayerokLink` (по одной попытке, паузы считает он сам).
        """
        if self._playerok_connected:
            return {"ok": True,
                    "message": "Уже подключен к Playerok",
                    "username": self.account.username if self.account else None}

        if self._playerok_connecting:
            return {"ok": False, "message": "Подключение уже выполняется", "username": None}

        self._playerok_connecting = True
        try:
            if self.account is None:
                self.account = Account(
                    cookies=self.settings.playerok.cookies,
                    user_agent=self.settings.playerok.user_agent,
                    proxy=self._resolve_playerok_proxy_url(),
                    requests_timeout=int(self.settings.playerok.requests_timeout),
                    **self._account_callbacks(),
                )

            logger.info("Авторизуемся на Playerok (ручное подключение)…")
            auth_attempts = max(1, attempts)
            for attempt in range(1, auth_attempts + 1):
                try:
                    await asyncio.to_thread(self.account.get)
                    await asyncio.to_thread(self.account.get_balance)
                    break
                except RequestSendingError as exc:
                    if attempt == auth_attempts:
                        raise
                    logger.warning("Сеть недоступна (попытка {}/{}): {} — повтор через 10 с",
                                   attempt, auth_attempts, exc)
                    await asyncio.sleep(10)

            balance = (self.account.profile.balance.value
                       if self.account.profile and self.account.profile.balance else "?")
            logger.success("Авторизованы как {} (баланс: {})", self.account.username, balance)

            if self.autodelivery_manager is None:
                self._build_autodelivery_manager()

            self.plugin_manager.attach_to_account(self.account)
            if not self._plugins_loaded:
                self.plugin_manager.load_plugins()
                self._plugins_loaded = True

            if self.dispatcher is not None and self.bot is not None:
                self.plugin_manager.register_tg_handlers(self.dispatcher, self.bot)

            self.runner = Runner(
                self.account,
                plugin_manager=self.plugin_manager,
                autodelivery_manager=self.autodelivery_manager,
            )
            self.runner.poll_profile = lambda: self.settings.modules.online

            self._runner_thread = threading.Thread(target=self._runner_thread_loop, daemon=True,
                                                   name="fixer-runner")
            self._runner_thread.start()
            self._consume_task = self.spawn(self._consume_events())
            self._start_deals_in_work()
            self._start_autoraise()
            self.spawn(self._notify_interrupted_deliveries())

            self._playerok_connected = True
            logger.success("Playerok API подключён")
            self.playerok_link.on_connected()

            # Отдельного уведомления «Playerok подключён» нет: результат подключения и так
            # виден — сообщение с кнопкой превращается в главное меню (см. cb_connect_playerok).

            return {"ok": True, "message": f"Подключён как {self.account.username}",
                    "username": self.account.username}

        except Exception as exc:
            logger.error("Ошибка подключения к Playerok: {}", exc)
            return {"ok": False, "message": str(exc), "username": None}
        finally:
            self._playerok_connecting = False

    async def disconnect_playerok(self) -> dict:
        """Отключается от Playerok API вручную (кнопка в TG-панели)."""
        if not self._playerok_connected:
            return {"ok": True, "message": "Уже отключен от Playerok"}

        try:
            if self.runner is not None:
                with contextlib.suppress(Exception):
                    self.runner.stop()
            if self._runner_thread is not None:
                await asyncio.to_thread(self._runner_thread.join, 5.0)
                self._runner_thread = None
            if self._consume_task is not None:
                self._consume_task.cancel()
                self._consume_task = None

            self.runner = None
            self.account = None
            self._playerok_connected = False
            logger.info("Playerok API отключён")

            # Уведомляем админов об отключении
            if self.notifier is not None:
                try:
                    await self.notifier.notify_playerok_disconnected()
                except Exception as exc:
                    logger.warning("Не удалось отправить уведомление об отключении: {}", exc)

            return {"ok": True, "message": "Отключено от Playerok"}

        except Exception as exc:
            logger.error("Ошибка отключения от Playerok: {}", exc)
            return {"ok": False, "message": str(exc)}

    async def restart_playerok_connection(self) -> None:
        """Аккуратно пересобирает Account/Runner с новыми cookies (кнопка «🔑 Обновить токен»).

        Без уведомлений «отключён/подключён»: результат виден по «✅ Токен принят» и
        «✅ Успешное подключение» от фонового цикла playerok_link."""
        if self.runner is not None:
            with contextlib.suppress(Exception):
                self.runner.stop()
        if self._runner_thread is not None:
            with contextlib.suppress(Exception):
                await asyncio.to_thread(self._runner_thread.join, 5.0)
            self._runner_thread = None
        if self._consume_task is not None:
            self._consume_task.cancel()
            self._consume_task = None
        self.runner = None
        self.account = None
        self._playerok_connected = False
        self._playerok_connecting = False
        logger.info("Playerok: переподключаюсь с новым токеном")
        self.playerok_link.start_reconnect(notify=False)

    # ------------------------------------------------------------------
    # Жизненный цикл
    # ------------------------------------------------------------------

    async def run(self) -> None:
        """Запускает Fixer и работает до `request_shutdown()` (или сигнала SIGTERM/SIGINT)."""
        self.loop = asyncio.get_running_loop()
        self.event_queue = asyncio.Queue()
        self._stop_event = asyncio.Event()

        for sig in (signal.SIGINT, signal.SIGTERM):
            with contextlib.suppress(NotImplementedError):
                self.loop.add_signal_handler(sig, self.request_shutdown)

        # --- Проверяем offline_mode ---
        offline_mode = self.offline
        #: Текст ошибки, если Playerok не ответил при обычном (не --offline) запуске.
        startup_error: str | None = None

        if not offline_mode:
            # --- Аккаунт Playerok ---
            self.account = Account(
                cookies=self.settings.playerok.cookies,
                user_agent=self.settings.playerok.user_agent,
                proxy=self._resolve_playerok_proxy_url(),
                requests_timeout=int(self.settings.playerok.requests_timeout),
                **self._account_callbacks(),
            )
            logger.info("Авторизуемся на Playerok…")
            try:
                await asyncio.to_thread(self.account.get)
                await asyncio.to_thread(self.account.get_balance)
            except Exception as exc:
                # Не завершаемся (иначе systemd перезапускал бы нас по кругу, а Telegram молчал бы):
                # работаем как в оффлайне и подключаемся в фоне — см. playerok_link.py.
                startup_error = str(exc) or type(exc).__name__
                logger.error("Playerok недоступен при старте: {} — подключусь в фоне", startup_error)
                self.account = None
                offline_mode = True

        if not offline_mode:
            balance = self.account.profile.balance.value if self.account.profile and self.account.profile.balance else "?"
            logger.success("Авторизованы как {} (баланс: {})", self.account.username, balance)

            # --- Менеджеры библиотеки ---
            self._build_autodelivery_manager()

            # --- Плагины ---
            self.plugin_manager.attach_to_account(self.account)
            self.plugin_manager.load_plugins()
            self._plugins_loaded = True

            # --- Runner ---
            self.runner = Runner(
                self.account,
                plugin_manager=self.plugin_manager,
                autodelivery_manager=self.autodelivery_manager,
            )
            self.runner.poll_profile = lambda: self.settings.modules.online

            self._playerok_connected = True
        else:
            if startup_error is None:
                logger.warning("🔧 OFFLINE MODE: Playerok API отключён. Работает только Telegram-панель.")
                logger.info("Для подключения к Playerok используйте кнопку в меню /menu → Система → Подключить Playerok")
            self.plugin_manager.load_plugins()
            self._plugins_loaded = True

        # --- Модули ---
        from .modules import build_modules
        self.modules = build_modules(self)

        # --- Telegram ---
        if self.settings.telegram.token:
            from .tg.bot import setup_telegram
            self.bot, self.dispatcher, self.notifier = setup_telegram(self)

            # Уведомление о выключении от прошлого запуска: удалить (или свернуть, если старое).
            # Раньше вызывалось до создания бота и потому никогда не срабатывало.
            await self._cleanup_shutdown_message()
            
            # === НОВОЕ: даём плагинам зарегистрировать свои команды ===
            self.plugin_manager.register_tg_handlers(self.dispatcher, self.bot)
            
            self.spawn(self._tg_polling())
        else:
            logger.warning("Токен Telegram-бота не задан — панель управления и уведомления недоступны.")

        for module in self.modules:
            await module.on_start()

        # Запускаем Runner только если не в offline_mode
        if not offline_mode and self.runner is not None:
            self._runner_thread = threading.Thread(
                target=self._runner_thread_loop,
                daemon=True,
                name="fixer-runner"
            )
            self._runner_thread.start()
            self.spawn(self._consume_events())
            self._start_deals_in_work()
            self._start_autoraise()

        logger.success("FixerPlayerok запущен. Модули: {}", ", ".join(
            name for name in type(self.settings.modules).model_fields
            if getattr(self.settings.modules, name)
        ) or "—")

        # Слежение за обрывами связи во время работы (молчит, пока Playerok не подключён).
        self.spawn(self.playerok_link.watch())
        # Сторож токена: раз в минуту лёгкий запрос viewer — поймать просрочку сразу.
        self.spawn(self.token_watchdog.run())

        if offline_mode:
            logger.info("Статус: {}", "OFFLINE MODE — только Telegram-панель" if startup_error is None
                        else "Playerok недоступен — подключаюсь в фоне")
            # Стандартное стартовое уведомление (с кнопкой «В главное меню»)
            if self.notifier is not None:
                try:
                    logger.info("Отправляем стартовое уведомление (offline)...")
                    await self.notifier.notify_started(missed_deals=[])
                    logger.success("Стартовое уведомление успешно отправлено")
                except Exception as exc:
                    logger.exception("ОШИБКА при отправке стартового уведомления: {}", exc)
            if startup_error is not None:
                # После стартового — отдельное «⚠️ Playerok недоступен» и попытки в фоне.
                self.playerok_link.start_reconnect(startup_error)
        else:
            # --- Собираем пропущенные сделки (за время простоя) ---
            missed_deals = []
            try:
                from datetime import datetime, timedelta, timezone
                deals_response = await asyncio.to_thread(self.account.get_deals, count=50)
                if deals_response:
                    threshold = datetime.now(timezone.utc) - timedelta(hours=24)
                    
                    # Максимально безопасное извлечение списка сделок
                    deals_list = []
                    if hasattr(deals_response, 'edges'): deals_list = deals_response.edges
                    elif hasattr(deals_response, 'deals'): deals_list = deals_response.deals
                    elif hasattr(deals_response, '__iter__'): deals_list = list(deals_response)
                    elif isinstance(deals_response, dict):
                        deals_list = deals_response.get('edges', []) or deals_response.get('deals', []) or []

                    for deal_edge in deals_list:
                        deal = getattr(deal_edge, 'node', None) or (deal_edge.get('node') if isinstance(deal_edge, dict) else deal_edge)
                        if not deal: continue
                        
                        raw_status = getattr(deal, 'raw_status', None) or getattr(deal, 'status', None)
                        if not raw_status: continue
                        
                        status_name = raw_status.name if hasattr(raw_status, 'name') else str(raw_status)
                        if status_name in ("PAID", "CONFIRMED"):
                            created = getattr(deal, "created_at", None)
                            if created and created >= threshold:
                                missed_deals.append(deal)
            except Exception as exc:
                logger.warning("Не удалось проверить пропущенные сделки: {}", exc)

            # === ГАРАНТИРОВАННАЯ ОТПРАВКА УВЕДОМЛЕНИЯ ===
            logger.info("=== ПРОВЕРКА ПЕРЕД ОТПРАВКОЙ: self.notifier = {} ===", self.notifier is not None)
            if self.notifier is not None:
                try:
                    logger.info("=== ОТПРАВЛЯЕМ СТАРТОВОЕ УВЕДОМЛЕНИЕ (с кнопкой меню) ===")
                    await self.notifier.notify_started(missed_deals=missed_deals)
                    logger.success("=== Стартовое уведомление УСПЕШНО отправлено ===")
                except Exception as exc:
                    logger.exception("=== КРИТИЧЕСКАЯ ОШИБКА при отправке уведомления: {} ===", exc)
            else:
                logger.error("=== self.notifier равен None! Бот не может отправить уведомление ===")
            self.spawn(self._notify_interrupted_deliveries())

        await self._stop_event.wait()
        await self._shutdown()

    async def _shutdown(self) -> None:
        logger.info("Останавливаем FixerPlayerok…")

        await self._notify_shutdown()

        for module in self.modules:
            with contextlib.suppress(Exception):
                await module.on_stop()
        if self.runner is not None:
            with contextlib.suppress(Exception):
                self.runner.stop()
        if self._runner_thread is not None:
            await asyncio.to_thread(self._runner_thread.join, 5.0)
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        if self.bot is not None:
            with contextlib.suppress(Exception):
                await self.bot.session.close()
        logger.info("FixerPlayerok остановлен.")

    async def _notify_shutdown(self) -> None:
        """Отправляет уведомление в Telegram о выключении бота с кнопкой и сохраняет ID сообщений."""
        if self.bot is None:
            return

        try:
            admin_ids = self.settings.telegram.admin_ids
        except AttributeError:
            logger.warning("Не удалось получить admin_ids для уведомления о выключении")
            return

        if not admin_ids:
            return

        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

        keyboard = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="До завтра 👋", callback_data="shutdown_ack")
        ]])

        saved_messages = []
        for admin_id in admin_ids:
            try:
                msg = await self.bot.send_message(
                    chat_id=admin_id,
                    text="🌙 Отбой на сегодня, закругляемся.",
                    reply_markup=keyboard,
                )
                saved_messages.append({"chat_id": admin_id, "message_id": msg.message_id})
                logger.info("Уведомление о выключении отправлено админу {}", admin_id)
            except Exception as exc:
                logger.warning("Не удалось отправить уведомление админу {}: {}", admin_id, exc)

        if saved_messages:
            try:
                os.makedirs("storage", exist_ok=True)
                with open(self.SHUTDOWN_MSG_FILE, "w", encoding="utf-8") as f:
                    json.dump(saved_messages, f, ensure_ascii=False)
            except Exception as exc:
                logger.warning("Не удалось сохранить ID сообщения о выключении: {}", exc)

    async def _cleanup_shutdown_message(self) -> None:
        """Удаляет уведомление о выключении от предыдущего запуска бота."""
        if self.bot is None:
            return
        if not os.path.isfile(self.SHUTDOWN_MSG_FILE):
            return

        try:
            with open(self.SHUTDOWN_MSG_FILE, "r", encoding="utf-8") as f:
                messages = json.load(f)
        except Exception as exc:
            logger.warning("Не удалось прочитать файл уведомления о выключении: {}", exc)
            messages = []

        for item in messages:
            try:
                await self.bot.delete_message(
                    chat_id=item["chat_id"],
                    message_id=item["message_id"],
                )
                logger.info("Удалено предыдущее уведомление о выключении у админа {}", item["chat_id"])
            except Exception as exc:
                # Старше 48 часов Telegram удалить не даёт — сворачиваем в «✖️ Меню закрыто.».
                logger.debug("Не удалось удалить сообщение {}: {} — сворачиваю", item.get("message_id"), exc)
                try:
                    await self.bot.edit_message_text(
                        self.l10n("menu_closed"),
                        chat_id=item["chat_id"],
                        message_id=item["message_id"],
                        reply_markup=None,
                    )
                except Exception as exc2:
                    logger.debug("Не удалось свернуть сообщение {}: {}", item.get("message_id"), exc2)

        try:
            os.remove(self.SHUTDOWN_MSG_FILE)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Фоновые циклы
    # ------------------------------------------------------------------

    def _runner_thread_loop(self) -> None:
        """Крутится в фоновом потоке: события Runner пересылаются в asyncio-очередь."""
        try:
            for event in self.runner.listen(requests_delay=self.settings.playerok.requests_delay,
                                            ignore_exceptions=True):
                self.loop.call_soon_threadsafe(self.event_queue.put_nowait, event)
        except Exception as exc:
            logger.exception("Поток Runner упал")
            self.loop.call_soon_threadsafe(self.event_queue.put_nowait, exc)

    async def _consume_events(self) -> None:
        """Раздаёт события из очереди модулям и уведомлениям (ошибка одного не роняет остальных)."""
        while True:
            event = await self.event_queue.get()
            if isinstance(event, BaseException):
                if self.notifier is not None:
                    with contextlib.suppress(Exception):
                        await self.notifier.notify_error(f"{type(event).__name__}: {event}")
                continue
            try:
                self.deals_in_work.on_event(event)
            except Exception:
                logger.exception("Ошибка «Сделок в работе» при обработке события {}", type(event).__name__)
            for module in self.modules:
                try:
                    await module.on_event(event)
                except Exception:
                    logger.exception("Ошибка модуля {} при обработке события {}",
                                     module.name, type(event).__name__)
            if self.notifier is not None:
                try:
                    await self.notifier.on_event(event)
                except Exception:
                    logger.exception("Ошибка при отправке уведомления о событии {}", type(event).__name__)

    @staticmethod
    def _is_getupdates_conflict(exc: Exception) -> bool:
        """409 от getUpdates: опрос этого бот-токена уже ведёт другой экземпляр."""
        if any(base.__name__ == "TelegramConflictError" for base in type(exc).__mro__):
            return True
        return "terminated by other getUpdates" in str(exc).lower()

    async def _tg_polling(self) -> None:
        """Long-polling aiogram (отменяется при остановке Fixer)."""
        conflict_alerted = False
        while True:
            try:
                await self.dispatcher.start_polling(self.bot, handle_signals=False)
                return
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                if not self._is_getupdates_conflict(exc):
                    logger.exception("Polling Telegram-бота упал")
                    return
                # 409: getUpdates уже крутит другой экземпляр с этим же токеном бота.
                # sendMessage при этом работает — алерт дойдёт.
                logger.error("Telegram: конфликт getUpdates — похоже, запущен второй Fixer: {}", exc)
                if not conflict_alerted and self.notifier is not None:
                    conflict_alerted = True
                    from .origin import origin_suffix
                    with contextlib.suppress(Exception):
                        await self.notifier.notify_warning(
                            self.l10n("notif_dupe_detected", origin=await origin_suffix(self)))
                # Панель опрашивать всё равно некому — пробуем снова через 5 минут:
                # если второй экземпляр остановили, опрос восстановится сам.
                await asyncio.sleep(300)