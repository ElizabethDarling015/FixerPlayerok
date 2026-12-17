"""Роутеры TG-панели Fixer (по роутеру на раздел)."""
from __future__ import annotations

from aiogram import Dispatcher

from . import (autodelivery, autoraise, autoresponse, backup, blacklist_panel, chats, deal_actions,
               deals_in_work, digest_time, items, last_deals, logs, menu, night, notifications,
               playerok_link, plugins_panel, profile, proxy, read_all, replies, stats, system,
               token_update, topup, withdrawal)

def setup_routers(dispatcher: Dispatcher) -> None:
    """Подключает все роутеры панели. `replies` — последним (catch-all для reply-сообщений)."""
    # Сторож режима «живой диалог» — должен видеть ВСЕ callback-кнопки панели.
    chats.setup_chat_mode_guard(dispatcher)

    # Чаты — ДО menu: callback "chats" обязан обрабатывать раздел, а не заглушка.
    dispatcher.include_router(chats.router)
    # Ввод токена — сразу за чатами: пока режим активен, текст админа это токен,
    # а не сообщение панели (фильтр пропускает чужие тексты дальше по цепочке).
    dispatcher.include_router(token_update.router)
    dispatcher.include_router(menu.router)
    dispatcher.include_router(night.router)
    dispatcher.include_router(digest_time.router)
    dispatcher.include_router(read_all.router)
    dispatcher.include_router(autodelivery.router)
    dispatcher.include_router(autoresponse.router)
    dispatcher.include_router(blacklist_panel.router)
    dispatcher.include_router(notifications.router)
    dispatcher.include_router(deal_actions.router)
    dispatcher.include_router(last_deals.router)
    dispatcher.include_router(deals_in_work.router)
    dispatcher.include_router(items.router)
    dispatcher.include_router(withdrawal.router)
    dispatcher.include_router(topup.router)
    dispatcher.include_router(stats.router)
    dispatcher.include_router(profile.router)
    dispatcher.include_router(backup.router)
    dispatcher.include_router(logs.router)
    dispatcher.include_router(autoraise.router)
    dispatcher.include_router(system.router)
    dispatcher.include_router(playerok_link.router)
    dispatcher.include_router(proxy.router)
    dispatcher.include_router(plugins_panel.router)
    dispatcher.include_router(replies.router)