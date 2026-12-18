"""Раздел «Система»: логи, бэкап, обновление с GitHub, тесты UI, выключение."""
from __future__ import annotations

import asyncio
import html
import os

from datetime import datetime, timedelta, timezone

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import (CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup,
                           LinkPreviewOptions)
from aiogram.utils.keyboard import InlineKeyboardBuilder
from loguru import logger

from ...self_update import DEFAULT_REPO, check_versions, update_from_github
from ..chat_kinds import SUPPORT_TITLE
from ..notifications import (build_new_deal_text, build_payout_details, build_started_text, new_deal_keyboard,
                             started_keyboard)
from .common import nav_row, pager_row, safe_edit
from .menu import build_main_menu

router = Router(name="system")



def build_system_menu(fixer) -> tuple[str, object]:
    l10n = fixer.l10n
    builder = InlineKeyboardBuilder()

    # Новые кнопки для перенесённых разделов
    builder.button(text=l10n("menu_section_toggles"), callback_data="gl")
    builder.button(text=l10n("menu_section_blacklist"), callback_data="bl")
    builder.button(text=l10n("menu_section_autoresponse"), callback_data="ar")
    builder.button(text=l10n("menu_section_notifications"), callback_data="nt")

    builder.button(text=l10n("menu_section_profile"), callback_data="pf")
    builder.button(text=l10n("token_btn_update"), callback_data="tok:update")  # принудительное обновление токена
    builder.button(text=l10n("sys_btn_logs"), callback_data="sys:logs")
    builder.button(text=l10n("sys_btn_backup"), callback_data="bk")

    # Кнопка подключения/отключения + её описание в тексте
    if fixer.playerok_connected:
        builder.button(text="🔌 Отключить Playerok", callback_data="sys:disconnect_playerok")
        conn_hint = "• 🔌 Отключить Playerok — остановить слежение за событиями и отключиться от API без перезапуска"
    else:
        builder.button(text="🔗 Подключиться к Playerok", callback_data="sys:connect_playerok")
        conn_hint = "• 🔗 Подключиться к Playerok — авторизоваться и запустить слежение за событиями без перезапуска"

    builder.button(text=l10n("sys_btn_tests"), callback_data="sys:tests")
    builder.button(text=l10n("sys_btn_update"), callback_data="sys:update")
    builder.button(text="🌐 Прокси", callback_data="px:menu")

    # Кнопка очистки уведомлений (открывает подменю с выбором периода)
    builder.button(text=l10n("sys_btn_clear"), callback_data="sys:clear_confirm")
    builder.button(text=l10n("btn_close"), callback_data="close")

    builder.adjust(2)
    builder.row(*nav_row(l10n))

    # Подсказки: что делает каждая кнопка раздела
    text = (
        l10n("settings_title") + "\n\n"
        "• 🎛 Глобальные переключатели — включение/выключение модулей бота\n"
        "• 🚫 Чёрный список — покупатели, о покупках которых приходит предупреждение\n"
        "• ⌨️ Быстрые ответы — заготовки для покупателей: <code>!!команда</code> в чате отправляет готовый текст\n"
        "• 🔔 Уведомления — выбор типов уведомлений\n"
        "• 👤 Профиль — аккаунт Playerok: рейтинг, баланс, лоты и продажи\n"
        "• 🔑 Обновить токен — принудительно ввести свежий токен Playerok (в этом же сообщении)\n"
        "• 📄 Логи — журнал бота с фильтрами и скачиванием\n"
        "• 💾 Бэкап конфигов — экспорт и импорт настроек одним архивом\n"
        f"{conn_hint}\n"
        "• 🧪 Тесты — отправить тестовые уведомления для настройки UI\n"
        "• ⬇️ Обновить с GitHub — скачать последнюю версию и перезапустить бота\n"
        "• 🌐 Прокси — подключение Fixer к Playerok через прокси (REST + WebSocket)\n"
        "• 🗑 Очистить — удалить уведомления из Telegram (логи сохранятся)\n"
        "• ❌ Закрыть — закрыть это меню"
    )

    return text, builder.as_markup()


#: Кнопки меню «Тесты» по страницам: (ключ локали, callback).
#: Стр. 1 — сообщения, поддержка и сделки; стр. 2 — проблемы, модули и служебные.
TEST_PAGES: list[list[tuple[str, str]]] = [
    [
        ("test_user_message", "test:user_msg"),
        ("test_support_message", "test:support_msg"),
        ("test_support_in_deal", "test:support_in_deal"),
        ("test_system_notice", "test:system_notice"),
        ("test_staff_event", "test:staff_event"),
        ("test_staff_finished", "test:staff_finished"),
        ("test_payout", "test:payout"),
        ("test_item_expiring", "test:item_expiring"),
        ("test_item_expiring_plain", "test:item_expiring_plain"),
        ("test_item_expiring_soon", "test:item_expiring_soon"),
        ("test_new_deal", "test:new_deal"),
        ("test_deal_confirmed", "test:deal_confirmed"),
        ("test_delivery_ok", "test:delivery_ok"),
        ("test_delivery_failed", "test:delivery_failed"),
        ("test_new_review", "test:new_review"),
    ],
    [
        ("test_deal_problem", "test:deal_problem"),
        ("test_problem_resolved", "test:problem_resolved"),
        ("test_rolled_back", "test:rolled_back"),
        ("test_blacklist", "test:blacklist"),
        ("test_item_raised", "test:item_raised"),
        ("test_no_balance", "test:no_balance"),
        ("test_raise_limit", "test:raise_limit"),
        ("test_stock_low", "test:stock_low"),
        ("test_stock_empty", "test:stock_empty"),
        ("test_delivery_interrupted", "test:delivery_interrupted"),
        ("test_delivery_doubtful", "test:delivery_doubtful"),
        ("test_item_expired", "test:item_expired"),
        ("test_item_expired_plain", "test:item_expired_plain"),
        ("test_error", "test:error"),
        ("test_started", "test:started"),
        ("test_playerok_unavailable", "test:playerok_unavailable"),
        ("test_playerok_lost", "test:playerok_lost"),
        ("test_token_dead", "test:token_dead"),
        ("test_token_refreshed", "test:token_refreshed"),
        ("test_token_restored", "test:token_restored"),
    ],
]


def _test_page_of(callback: str) -> int:
    for page, buttons in enumerate(TEST_PAGES):
        if any(cb == callback for _, cb in buttons):
            return page
    return 0


def _sample_markup(l10n, callback: str):
    """Кнопка «Назад» образца — на ту страницу тестов, где он лежит."""
    page = _test_page_of(callback)
    builder = InlineKeyboardBuilder()
    builder.button(text=l10n("btn_back"), callback_data=f"sys:tests:{page}" if page else "sys:tests")
    return builder.as_markup()


def build_tests_menu(fixer, page: int = 0) -> tuple[str, object]:
    """Меню тестов UI для настройки внешнего вида уведомлений (две страницы)."""
    l10n = fixer.l10n
    page = max(0, min(page, len(TEST_PAGES) - 1))
    builder = InlineKeyboardBuilder()
    for key, callback in TEST_PAGES[page]:
        builder.button(text=l10n(key), callback_data=callback)
    builder.adjust(2)
    pager = pager_row("sys:tests", page, len(TEST_PAGES))
    if pager:
        builder.row(*pager)
    builder.row(*nav_row(l10n, "sys"))

    text = (
        l10n("test_title") + "\n\n"
        + l10n("test_page_" + str(page + 1)) + "\n\n"
        "Отправьте тестовое уведомление, чтобы увидеть его внешний вид и настроить под себя.\n\n"
        "💡 <i>Совет: редактируйте строки в <code>fixer/locales/ru.py</code> и перезапускайте тесты для живой настройки!</i>"
    )

    return text, builder.as_markup()


# ------------------------------------------------------------------
# Обработчики раздела "Система"
# ------------------------------------------------------------------

@router.callback_query(F.data == "sys")
async def cb_menu(query: CallbackQuery, fixer) -> None:
    text, markup = build_system_menu(fixer)
    await safe_edit(query.message, text, markup)
    await query.answer()


def build_logs_view(fixer) -> tuple[str, object]:
    """Экран «📄 Логи» (по умолчанию: предупреждения и выше за последний час). Им же пользуется
    кнопка «📄 Логи» в «⚠️ Потеряна связь с Playerok» (там он открывается новым сообщением)."""
    from .logs import build_default_screen
    return build_default_screen(fixer)


@router.callback_query(F.data == "sys:clear_confirm")
async def cb_clear_confirm(query: CallbackQuery, fixer) -> None:
    """Подменю выбора периода очистки."""
    l10n = fixer.l10n
    builder = InlineKeyboardBuilder()
    builder.button(text=l10n("clear_today"), callback_data="sys:clear:today")
    builder.button(text=l10n("clear_week"), callback_data="sys:clear:week")
    builder.button(text=l10n("clear_all"), callback_data="sys:clear:all")
    builder.row(*nav_row(l10n, "sys"))
    text = (
        l10n("clear_title") + "\n\n"
        "⚠️ Сообщения удалятся только из Telegram.\n"
        "Логи бота останутся нетронутыми.\n\n"
        "Выберите период:"
    )
    await safe_edit(query.message, text, builder.as_markup())
    await query.answer()


@router.callback_query(F.data == "sys:clear:today")
async def cb_clear_today(query: CallbackQuery, fixer) -> None:
    """Очистка уведомлений за сегодня (с 00:00 UTC)."""
    l10n = fixer.l10n
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    result = await fixer.notifier.clear_notifications(since_timestamp=today_start.timestamp())
    await query.answer(
        l10n("clear_result", removed=result["removed"], failed=result["failed"]),
        show_alert=True,
    )
    text, markup = build_system_menu(fixer)
    await safe_edit(query.message, text, markup)


@router.callback_query(F.data == "sys:clear:week")
async def cb_clear_week(query: CallbackQuery, fixer) -> None:
    """Очистка уведомлений за последние 7 дней."""
    l10n = fixer.l10n
    week_ago = datetime.now(timezone.utc) - timedelta(days=7)
    result = await fixer.notifier.clear_notifications(since_timestamp=week_ago.timestamp())
    await query.answer(
        l10n("clear_result", removed=result["removed"], failed=result["failed"]),
        show_alert=True,
    )
    text, markup = build_system_menu(fixer)
    await safe_edit(query.message, text, markup)


@router.callback_query(F.data == "sys:clear:all")
async def cb_clear_all(query: CallbackQuery, fixer) -> None:
    """Очистка всех накопленных уведомлений."""
    l10n = fixer.l10n
    result = await fixer.notifier.clear_notifications(since_timestamp=None)
    await query.answer(
        l10n("clear_result", removed=result["removed"], failed=result["failed"]),
        show_alert=True,
    )
    text, markup = build_system_menu(fixer)
    await safe_edit(query.message, text, markup)


@router.callback_query(F.data.regexp(r"^sys:tests(:\d+)?$"))
async def cb_tests(query: CallbackQuery, fixer) -> None:
    """Показать меню тестов UI (страница — после двоеточия)."""
    page = int(query.data.rsplit(":", 1)[1]) if query.data.count(":") == 2 else 0
    text, markup = build_tests_menu(fixer, page)
    await safe_edit(query.message, text, markup)
    await query.answer()


# ------------------------------------------------------------------
# Обработчики тестовых уведомлений (заменяют текущее сообщение)
# ------------------------------------------------------------------

@router.callback_query(F.data == "test:user_msg")
async def cb_test_user_msg(query: CallbackQuery, fixer) -> None:
    """Образец: сообщение покупателя."""
    l10n = fixer.l10n
    text = l10n(
        "notif_new_message",
        username="loner42",
        item="🌐 WebStorm — Лицензия навсегда | Lifetime [Автовыдача 24/7]",
        text="Здравствуйте! Подскажите, лицензия подойдёт для macOS?",
        deal=l10n("notif_deal_id_line", deal_id="1f1d6faf-6864-6a00-726e-34195bd780d6"),
    )
    markup = _sample_markup(l10n, "test:user_msg")
    await safe_edit(query.message, text, markup)
    await query.answer()

@router.callback_query(F.data == "test:support_msg")
async def cb_test_support_msg(query: CallbackQuery, fixer) -> None:
    """Образец: сообщение в отдельном чате поддержки."""
    l10n = fixer.l10n
    text = l10n(
        "notif_support_message",
        staff="🔰 Лилия Д.",
        text="Здравствуйте!\n\nПередали вашу заявку на рассмотрение.",
    )
    markup = _sample_markup(l10n, "test:support_msg")
    await safe_edit(query.message, text, markup)
    await query.answer()

@router.callback_query(F.data == "test:support_in_deal")
async def cb_test_support_in_deal(query: CallbackQuery, fixer) -> None:
    """Образец: сотрудник Playerok пишет в чате сделки с покупателем."""
    l10n = fixer.l10n
    text = l10n(
        "notif_support_in_deal_chat",
        staff="⚖️ Виктор Г.",
        buyer="loner42",
        item="🔑 ЧАТГПТ-5.6 PLUS ⭐️ ЛИЧНЫЙ АККАУНТ (1 МЕСЯЦ) ⚡️ АВТОВЫДАЧА",
        text="Здравствуйте! Покупатель сообщил о проблеме. Пожалуйста, предоставьте полный доступ к аккаунту в течение 24 часов.",
    )
    markup = _sample_markup(l10n, "test:support_in_deal")
    await safe_edit(query.message, text, markup)
    await query.answer()

@router.callback_query(F.data == "test:new_deal")
async def cb_test_new_deal(query: CallbackQuery, fixer) -> None:
    """Образец: новая сделка — отдельным сообщением, как настоящая: с обложкой лота (берётся
    обложка первого лота аккаунта) и теми же кнопками, что у лота с доп. складом («Подтвердить» и
    «Выдать доп.» в образце ничего не отправляют на Playerok). Если Playerok не подключён — без фото."""
    l10n = fixer.l10n
    text = build_new_deal_text(
        l10n,
        section="JetBrains → Подписки",
        item="🌐 WebStorm — Лицензия навсегда | Lifetime [Автовыдача 24/7]",
        buyer="homoSanyok",
        price="330",
        chat_id="123e4567-e89b-42d3-a456-426614174000",
        autodelivery=False,
    )
    # Как у лота с доп. складом: «✅ Подтвердить · ➖ Свернуть · 📦 Выдать доп.».
    markup = new_deal_keyboard(l10n, "test", extra=True, test=True)
    await _send_sample_with_photo(query, fixer, text, markup)
    await query.answer("🛒 Отправлено отдельным сообщением")


def with_test_close(l10n, markup=None) -> InlineKeyboardMarkup:
    """Кнопки образца + «❌ Закрыть» последним рядом. Только для тестовых уведомлений,
    которые приходят отдельным сообщением: у настоящих этой кнопки нет."""
    rows = [list(row) for row in (markup.inline_keyboard if markup is not None else [])]
    rows.append([InlineKeyboardButton(text=l10n("btn_close"), callback_data="close")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def _test_photo_url(fixer) -> str | None:
    """Обложка первого лота аккаунта — для образцов с фото (None, если Playerok не подключён)."""
    account = getattr(fixer, "account", None)
    if account is None:
        return None
    try:
        page = await asyncio.to_thread(account.get_my_items, None, 1)
        for it in (page.items if page and page.items else []):
            url = _get_test_item_url(it)
            if url:
                return url
    except Exception:
        return None
    return None


async def _send_sample_with_photo(query: CallbackQuery, fixer, text: str, markup=None) -> None:
    """Образец отдельным сообщением с обложкой лота; без обложки — текстом.
    Внизу — «❌ Закрыть», чтобы тестовое сообщение можно было удалить."""
    markup = with_test_close(fixer.l10n, markup)
    url = await _test_photo_url(fixer)
    if url:
        try:
            await query.message.answer_photo(url, caption=text, reply_markup=markup)
            return
        except Exception as exc:
            logger.debug("Образец с фото не ушёл: {} — шлю текстом", exc)
    await query.message.answer(text, reply_markup=markup)


async def _photo_sample(query: CallbackQuery, fixer, callback: str, text: str) -> None:
    """Образец, который в жизни приходит с фото: с обложкой — отдельным сообщением,
    без неё (Playerok не подключён) — на месте меню с кнопкой «Назад»."""
    url = await _test_photo_url(fixer)
    if url:
        try:
            await query.message.answer_photo(url, caption=text, reply_markup=with_test_close(fixer.l10n))
            await query.answer("📸 Отправлено отдельным сообщением")
            return
        except Exception as exc:
            logger.debug("Образец с фото не ушёл: {} — показываю текстом", exc)
    await safe_edit(query.message, text, _sample_markup(fixer.l10n, callback))
    await query.answer()

@router.callback_query(F.data == "test:deal_confirmed")
async def cb_test_deal_confirmed(query: CallbackQuery, fixer) -> None:
    """Тест: сделка подтверждена."""
    l10n = fixer.l10n
    text = l10n(
        "notif_deal_confirmed",
        section="World of Tanks → Валюта",
        item="Гем-пакет 1000 гемов",
        buyer="loner42",
        price="1500",
        chat_id="123e4567-e89b-42d3-a456-426614174000",
    )
    await _photo_sample(query, fixer, "test:deal_confirmed", text)


@router.callback_query(F.data == "test:new_review")
async def cb_test_new_review(query: CallbackQuery, fixer) -> None:
    """Тест: новый отзыв."""
    l10n = fixer.l10n
    text = l10n(
        "notif_new_review",
        rating="5",
        author="HappyBuyer",
        text="Отличный продавец! Всё получил быстро, товар соответствует описанию. Рекомендую! 👍",
    )
    
    markup = _sample_markup(l10n, "test:new_review")
    
    await safe_edit(query.message, text, markup)
    await query.answer()


@router.callback_query(F.data == "test:delivery_ok")
async def cb_test_delivery_ok(query: CallbackQuery, fixer) -> None:
    """Тест: успешная доставка."""
    l10n = fixer.l10n
    text = l10n(
        "notif_delivery_ok",
        section="Steam → Ключи",
        item="Ключ активации Windows 11",
        stock=l10n("ad_left", count=42),
    )
    
    markup = _sample_markup(l10n, "test:delivery_ok")
    
    await safe_edit(query.message, text, markup)
    await query.answer()


@router.callback_query(F.data == "test:error")
async def cb_test_error(query: CallbackQuery, fixer) -> None:
    """Тест: ошибка."""
    l10n = fixer.l10n
    text = l10n(
        "notif_error",
        error="ConnectionError: Не удалось подключиться к серверу Playerok (timeout after 15s)",
    )
    
    markup = _sample_markup(l10n, "test:error")
    
    await safe_edit(query.message, text, markup)
    await query.answer()


@router.callback_query(F.data == "test:payout")
async def cb_test_payout(query: CallbackQuery, fixer) -> None:
    """Образец: выплата с баланса (неизвестные поля в настоящем уведомлении не выводятся)."""
    l10n = fixer.l10n
    details = build_payout_details(
        l10n, amount=5100, method="СБП", status="✅ Успешно", date="19.08.2026, 11:58", balance=15230,
    )
    text = l10n(
        "notif_payout",
        details=details,
        text="Ваша выплата успешно проведена.\nСумма отправлена на указанные реквизиты",
    )
    markup = _sample_markup(l10n, "test:payout")
    await safe_edit(query.message, text, markup)
    await query.answer()

@router.callback_query(F.data == "test:item_expiring")
async def cb_test_item_expiring(query: CallbackQuery, fixer) -> None:
    """Тест: лот скоро снимут с продажи."""
    l10n = fixer.l10n
    text = l10n(
        "notif_item_expiring",
        item="🔥 Adobe Photoshop 2026 — Бессрочная лицензия | Автовыдача",
        section="Adobe → Софт",
        price="299 ₽",
        text="Ваш товар будет снят с продажи через 7 дней по истечении срока выставления.\n\nОбновите статус товара, чтобы продлить срок выставления",
    )
    await _photo_sample(query, fixer, "test:item_expiring", text)


@router.callback_query(F.data == "test:staff_event")
async def cb_test_staff_event(query: CallbackQuery, fixer) -> None:
    """Образец: сотрудник открыл чат («Смотрим чат…»); «Чат завершён» выглядит так же."""
    l10n = fixer.l10n
    text = l10n("notif_staff_started", staff="⚖️ Виктор Г.", place=html.escape(SUPPORT_TITLE))
    markup = _sample_markup(l10n, "test:staff_event")
    await safe_edit(query.message, text, markup)
    await query.answer()


@router.callback_query(F.data == "test:system_notice")
async def cb_test_system_notice(query: CallbackQuery, fixer) -> None:
    """Образец: уведомление площадки из чата «Уведомления Playerok»."""
    l10n = fixer.l10n
    lot = l10n("notif_system_lot",
               lot='<a href="https://playerok.com/products/example">📊 DataSpell — Лицензия навсегда | Lifetime</a>')
    text = l10n(
        "notif_system_message",
        text="Ваш товар заблокирован.\nПричина: ваше объявление о товаре размещено не в той категории.",
        lot=lot,
    )
    markup = _sample_markup(l10n, "test:system_notice")
    await query.message.edit_text(text, reply_markup=markup,
                                  link_preview_options=LinkPreviewOptions(is_disabled=True))
    await query.answer()


@router.callback_query(F.data == "test:blacklist")
async def cb_test_blacklist(query: CallbackQuery, fixer) -> None:
    """Образец: покупка покупателем из чёрного списка."""
    l10n = fixer.l10n
    text = l10n("notif_blacklist_deal", section="JetBrains → Подписки", buyer="cheater",
                item="🌐 WebStorm — Лицензия навсегда | Lifetime")
    markup = _sample_markup(l10n, "test:blacklist")
    await safe_edit(query.message, text, markup)
    await query.answer()



# ------------------------------------------------------------------
# Образцы второй страницы и недостающие с первой
# ------------------------------------------------------------------

async def _show_sample(query: CallbackQuery, fixer, callback: str, text: str, markup=None) -> None:
    await safe_edit(query.message, text, markup or _sample_markup(fixer.l10n, callback))
    await query.answer()


@router.callback_query(F.data == "test:staff_finished")
async def cb_test_staff_finished(query: CallbackQuery, fixer) -> None:
    """Образец: сотрудник завершил чат."""
    text = fixer.l10n("notif_staff_finished", staff="⚖️ Виктор Г.", place=html.escape(SUPPORT_TITLE))
    await _show_sample(query, fixer, "test:staff_finished", text)


@router.callback_query(F.data == "test:item_expiring_soon")
async def cb_test_item_expiring_soon(query: CallbackQuery, fixer) -> None:
    """Образец: напоминание бота за сутки до снятия (в настоящем — с фото лота
    и кнопками «⬆️ Обновить премиум» и «❌ Закрыть»)."""
    l10n = fixer.l10n
    text = l10n(
        "notif_item_expiring",
        item="🔥 Adobe Photoshop 2026 — Бессрочная лицензия | Автовыдача",
        section="Adobe → Софт",
        price="299 ₽",
        text=l10n("notif_item_expiring_soon_text", until="05.11.2026 в 14:42", left=l10n("left_hours", hours=23)),
    )
    await _show_sample(query, fixer, "test:item_expiring_soon", text)


@router.callback_query(F.data == "test:item_expired_plain")
async def cb_test_item_expired_plain(query: CallbackQuery, fixer) -> None:
    """Образец: «лот снят», когда бот не смог определить, какой это лот."""
    text = fixer.l10n("notif_item_expired_plain", text=fixer.l10n("notif_item_expired_bot_text"))
    await _show_sample(query, fixer, "test:item_expired_plain", text)


@router.callback_query(F.data == "test:item_expiring_plain")
async def cb_test_item_expiring_plain(query: CallbackQuery, fixer) -> None:
    """Образец: «лот скоро снимут», когда бот не смог определить, какой это лот."""
    text = fixer.l10n(
        "notif_item_expiring_plain",
        text="Ваш товар будет снят с продажи через 7 дней по истечении срока выставления.",
    )
    await _show_sample(query, fixer, "test:item_expiring_plain", text)


@router.callback_query(F.data == "test:deal_problem")
async def cb_test_deal_problem(query: CallbackQuery, fixer) -> None:
    text = fixer.l10n("notif_deal_problem", section="JetBrains → Подписки",
                      item="🌐 WebStorm — Лицензия навсегда | Lifetime",
                      deal_id="1f1c3b0d-05ec-6c10-17d6-9d024a8906ae")
    await _show_sample(query, fixer, "test:deal_problem", text)


@router.callback_query(F.data == "test:problem_resolved")
async def cb_test_problem_resolved(query: CallbackQuery, fixer) -> None:
    text = fixer.l10n("notif_deal_problem_resolved", section="JetBrains → Подписки",
                      deal_id="1f1c3b0d-05ec-6c10-17d6-9d024a8906ae")
    await _show_sample(query, fixer, "test:problem_resolved", text)


@router.callback_query(F.data == "test:rolled_back")
async def cb_test_rolled_back(query: CallbackQuery, fixer) -> None:
    text = fixer.l10n("notif_deal_rolled_back", section="JetBrains → Подписки",
                      item="🌐 WebStorm — Лицензия навсегда | Lifetime")
    await _show_sample(query, fixer, "test:rolled_back", text)


@router.callback_query(F.data == "test:item_raised")
async def cb_test_item_raised(query: CallbackQuery, fixer) -> None:
    l10n = fixer.l10n
    text = l10n("notif_item_raised", item="🔥 Adobe Photoshop 2026 — Бессрочная лицензия",
                place=l10n("raise_place", before=14), spent="13",
                budget=l10n("raise_budget_limit", window=l10n("raise_window_day"), total="57", limit="300"))
    await _show_sample(query, fixer, "test:item_raised", text)


@router.callback_query(F.data == "test:raise_limit")
async def cb_test_raise_limit(query: CallbackQuery, fixer) -> None:
    l10n = fixer.l10n
    text = l10n("notif_raise_limit",
                scope="",
                budget=l10n("raise_budget_limit", window=l10n("raise_window_day"), total="294", limit="300"),
                until="23:00")
    await _show_sample(query, fixer, "test:raise_limit", text)


@router.callback_query(F.data == "test:no_balance")
async def cb_test_no_balance(query: CallbackQuery, fixer) -> None:
    text = fixer.l10n("notif_insufficient_balance", item="🔥 Adobe Photoshop 2026 — Бессрочная лицензия",
                      price="13", available="7.5")
    await _show_sample(query, fixer, "test:no_balance", text)


@router.callback_query(F.data == "test:stock_empty")
async def cb_test_stock_empty(query: CallbackQuery, fixer) -> None:
    # Вторая часть — когда у склада включено «Снимать с продажи при пустом складе».
    text = (fixer.l10n("notif_stock_empty", stock="Windows 11 ключи")
            + "\n\n" + fixer.l10n("notif_stock_empty_paused"))
    await _show_sample(query, fixer, "test:stock_empty", text)


@router.callback_query(F.data == "test:stock_low")
async def cb_test_stock_low(query: CallbackQuery, fixer) -> None:
    """Образец: на складе осталось 10 позиций или меньше (один раз до пополнения)."""
    text = fixer.l10n("notif_stock_low", stock="Gemini 18 мес", left=10)
    await _show_sample(query, fixer, "test:stock_low", text)


@router.callback_query(F.data == "test:delivery_failed")
async def cb_test_delivery_failed(query: CallbackQuery, fixer) -> None:
    """Образец: товар не выдан (в настоящем — «❌ Закрыть» и «📦 Выдать со склада»)."""
    l10n = fixer.l10n
    text = l10n("notif_delivery_failed", section="Gemini → Подписки",
                item="⚡🌟 Gemini AI PRO | 18 МЕСЯЦЕВ | БЕЗ ВХОДА", buyer="buyer123",
                reason=l10n("adn_reason_empty", stock="Gemini 18 мес"))
    await _show_sample(query, fixer, "test:delivery_failed", text)


@router.callback_query(F.data == "test:delivery_interrupted")
async def cb_test_delivery_interrupted(query: CallbackQuery, fixer) -> None:
    """Образец: выдача прервалась (в настоящем — «🔁 Выдать ещё раз» и «✅ Выдано»)."""
    text = fixer.l10n("notif_delivery_interrupted", section="Gemini → Подписки",
                      item="⚡🌟 Gemini AI PRO | 18 МЕСЯЦЕВ | БЕЗ ВХОДА", buyer="buyer123")
    await _show_sample(query, fixer, "test:delivery_interrupted", text)


@router.callback_query(F.data == "test:delivery_doubtful")
async def cb_test_delivery_doubtful(query: CallbackQuery, fixer) -> None:
    """Образец: Playerok не ответил на отправку товара (в настоящем — кнопки «✅ Дошло»,
    «🔁 Отправить ещё раз», «↩️ Вернуть на склад»)."""
    l10n = fixer.l10n
    text = l10n("notif_delivery_doubtful", section="JetBrains → Подписки",
                item="🐹 GoLand — Лицензия навсегда | Lifetime", buyer="buyer123",
                why=l10n("adn_why_no_answer", error="Operation timed out after 15000 milliseconds"))
    await _show_sample(query, fixer, "test:delivery_doubtful", text)


@router.callback_query(F.data == "test:item_expired")
async def cb_test_item_expired(query: CallbackQuery, fixer) -> None:
    """Образец: лот снят по сроку (в настоящем — фото лота и кнопки «🔄 Выставить заново»
    и «❌ Закрыть»; приходит и по сообщению Playerok, и по проверке бота — один раз)."""
    l10n = fixer.l10n
    text = l10n("notif_item_expired", item="🌟 GEMINI AI PRO | 18 МЕСЯЦЕВ", section="Gemini → Подписки",
                price="222 ₽", text=l10n("notif_item_expired_bot_text"))
    await _show_sample(query, fixer, "test:item_expired", text)


@router.callback_query(F.data == "test:started")
async def cb_test_started(query: CallbackQuery, fixer) -> None:
    """Образец: «FixerPlayerok запущен» — отдельным сообщением, как настоящее (с кнопкой «Главное меню»)."""
    l10n = fixer.l10n
    text = build_started_text(
        l10n, username="seller", balance="15 230 ₽", missed_deals=2, unread_messages=3,
        modules="Авто-выдача, Автоподнятие, Сводка дня", connected=True,
    )
    await query.message.answer(text, reply_markup=with_test_close(l10n, started_keyboard(l10n)))
    await query.answer("🐦 Отправлено отдельным сообщением")


def _get_test_item_url(item) -> str | None:
    att = getattr(item, "attachment", None)
    if att and getattr(att, "url", None):
        return att.url
    for a in getattr(item, "attachments", None) or []:
        if getattr(a, "url", None):
            return a.url
    return None

# ------------------------------------------------------------------
# Остальные обработчики раздела "Система"
# ------------------------------------------------------------------

def update_versions_text(l10n, info) -> str:
    """Строка версий для экрана обновления: «fd10ee6 → 6bac635» с заголовками коммитов."""
    if not info.current:
        return l10n("sys_update_version_unknown", error=html.escape(info.error or "?"))
    current = l10n("sys_update_commit", sha=info.current, subject=html.escape(info.current_subject))
    if info.error or not info.latest:
        return (l10n("sys_update_version_current", current=current)
                + "\n" + l10n("sys_update_version_no_github", error=html.escape(info.error or "?")))
    if info.up_to_date:
        return l10n("sys_update_version_latest", current=current)
    latest = l10n("sys_update_commit", sha=info.latest, subject=html.escape(info.latest_subject))
    return l10n("sys_update_version_new", old=info.current, new=info.latest, current=current, latest=latest)


@router.callback_query(F.data == "sys:update")
async def cb_update_confirm(query: CallbackQuery, fixer) -> None:
    l10n = fixer.l10n
    await query.answer()
    await safe_edit(query.message, l10n("sys_update_checking"))
    info = await asyncio.to_thread(check_versions)
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text=l10n("sys_btn_update_yes"), callback_data="sys:update:yes"))
    builder.row(*nav_row(l10n, "sys"))
    await safe_edit(
        query.message,
        update_versions_text(l10n, info) + "\n\n" + l10n("sys_update_confirm", repo=DEFAULT_REPO),
        builder.as_markup(),
    )


@router.callback_query(F.data == "sys:update:yes")
async def cb_update(query: CallbackQuery, fixer) -> None:
    l10n = fixer.l10n
    await safe_edit(query.message, l10n("sys_update_running"))
    await query.answer()

    result = await asyncio.to_thread(update_from_github)
    if not result.ok:
        logger.warning("Обновление с GitHub не удалось ({}): {}", result.method, result.detail or result.message)
        detail = html.escape((result.detail or "")[:500])
        body = l10n("sys_update_failed", message=html.escape(result.message))
        if detail:
            body += f"\n<pre>{detail}</pre>"
        builder = InlineKeyboardBuilder()
        builder.row(*nav_row(l10n, "sys"))
        await safe_edit(query.message, body, builder.as_markup())
        return

    logger.info("Обновление с GitHub: {} — {}", result.message, result.detail)
    if result.changed:
        close = InlineKeyboardBuilder()
        close.button(text=l10n("btn_close"), callback_data="close")
        await safe_edit(
            query.message,
            l10n(
                "sys_update_ok_restart",
                message=html.escape(result.message),
                detail=html.escape((result.detail or "")[:400]),
            ),
            close.as_markup(),
        )
        fixer.request_restart()
        return

    builder = InlineKeyboardBuilder()
    builder.row(*nav_row(l10n, "sys"))
    await safe_edit(
        query.message,
        l10n("sys_update_ok", message=html.escape(result.message)),
        builder.as_markup(),
    )


@router.callback_query(F.data == "sys:connect_playerok")
async def cb_connect_playerok(query: CallbackQuery, fixer) -> None:
    """Подключение к Playerok: статус в сообщении, успех → главное меню, ошибка → alert + «Система»."""
    await safe_edit(query.message, "🔌 Подключаюсь…")

    result = await fixer.connect_playerok()

    if result["ok"]:
        await query.answer("✅ Подключено к Playerok")
        # Сообщение превращается в стартовое (как при онлайн-запуске)
        text, markup = build_main_menu(fixer)
        await safe_edit(query.message, text, markup)
    else:
        error_text = str(result["message"])
        # Для всплывающего алерта достаточно первого предложения — оно обычно и есть
        # суть ошибки ("Бот-проверка заметила..."), а инструкции после первой точки
        # ("Чтобы продолжить работу...") только загромождают маленькое окно алерта.
        # Полный текст без сокращений всё равно уходит в тело сообщения ниже.
        first_sentence = error_text.split(". ", 1)[0].rstrip(".") + "."
        alert_text = f"❌ Ошибка подключения: {first_sentence}"
        # answerCallbackQuery ограничен Telegram ~200 символами — на случай, если даже
        # одно предложение окажется длиннее, подстраховываемся обрезкой по символам.
        # Раньше это ограничение никак не проверялось, из-за чего запрос падал с
        # MESSAGE_TOO_LONG ДО восстановления меню ниже, и сообщение "🔌 Подключаюсь…"
        # оставалось висеть в чате навсегда.
        if len(alert_text) > 200:
            alert_text = alert_text[:197] + "…"
        try:
            await query.answer(alert_text, show_alert=True)
        except TelegramBadRequest as e:
            logger.warning("Не удалось показать алерт с ошибкой подключения: {}", e)
        text, markup = build_system_menu(fixer)
        # Полный (не обрезанный) текст ошибки — в тело сообщения, лимит там намного больше.
        text = f"❌ <b>Ошибка подключения к Playerok:</b>\n{html.escape(error_text)}\n\n{text}"
        await safe_edit(query.message, text, markup)


@router.callback_query(F.data == "sys:disconnect_playerok")
async def cb_disconnect_playerok(query: CallbackQuery, fixer) -> None:
    """Отключение от Playerok: статус в сообщении, затем снова меню «Система»."""
    await safe_edit(query.message, "🔌 Отключаюсь…")

    result = await fixer.disconnect_playerok()

    await query.answer(result["message"], show_alert=not result["ok"])
    text, markup = build_system_menu(fixer)
    await safe_edit(query.message, text, markup)

# ------------------------------------------------------------------
# Обработчик кнопки "До завтра" из уведомления о выключении
# ------------------------------------------------------------------

@router.callback_query(F.data == "shutdown_ack")
async def cb_shutdown_ack(query: CallbackQuery, fixer) -> None:
    """Удаляет уведомление о выключении и очищает файл с сохранёнными ID сообщений.

    Сообщение старше 48 часов Telegram удалить не даёт — тогда оно превращается
    в «✖️ Меню закрыто.» без кнопки (как у «❌ Закрыть»)."""
    deleted = False
    try:
        await query.message.delete()
        deleted = True
    except Exception as exc:
        logger.debug("Уведомление о выключении не удалить ({}) — сворачиваю", exc)
        try:
            await query.message.edit_text(fixer.l10n("menu_closed"), reply_markup=None)
        except Exception as exc2:
            logger.debug("Уведомление о выключении не свернуть: {}", exc2)
    
    # Удаляем файл с сохранёнными ID сообщений
    shutdown_file = fixer.SHUTDOWN_MSG_FILE
    try:
        if os.path.isfile(shutdown_file):
            os.remove(shutdown_file)
            logger.info("Удалён файл уведомления о выключении: {}", shutdown_file)
    except Exception:
        pass
    
    # Пытаемся ответить на callback, но игнорируем ошибку "query is too old"
    try:
        await query.answer("Сообщение удалено" if deleted else None)
    except Exception:
        pass


# ------------------------------------------------------------------
# Образцы: связь с Playerok (предупреждение и во что оно превращается)
# ------------------------------------------------------------------

@router.callback_query(F.data == "test:playerok_unavailable")
async def cb_test_playerok_unavailable(query: CallbackQuery, fixer) -> None:
    """Образец: Playerok не ответил при запуске; ниже — каким сообщение станет после подключения."""
    l10n = fixer.l10n
    text = (l10n("notif_playerok_unavailable",
                 reason="Ошибка при попытке отправить запрос к https://playerok.com/graphql")
            + "\n\n" + l10n("test_playerok_then") + "\n\n" + l10n("notif_playerok_connected"))
    await _show_sample(query, fixer, "test:playerok_unavailable", text)


@router.callback_query(F.data == "test:playerok_lost")
async def cb_test_playerok_lost(query: CallbackQuery, fixer) -> None:
    """Образец: обрыв связи во время работы; ниже — каким сообщение станет, когда связь вернётся."""
    l10n = fixer.l10n
    text = (l10n("notif_playerok_lost")
            + "\n\n" + l10n("test_playerok_then") + "\n\n" + l10n("notif_playerok_restored"))
    await _show_sample(query, fixer, "test:playerok_lost", text)


@router.callback_query(F.data == "test:token_dead")
async def cb_test_token_dead(query: CallbackQuery, fixer) -> None:
    """Образец: токен просрочен, бот слеп."""
    l10n = fixer.l10n
    await _show_sample(query, fixer, "test:token_dead", l10n("notif_token_dead", since="16:40"))


@router.callback_query(F.data == "test:token_restored")
async def cb_test_token_restored(query: CallbackQuery, fixer) -> None:
    """Образец: токен ожил, простой измерен."""
    l10n = fixer.l10n
    await _show_sample(query, fixer, "test:token_restored",
                       l10n("notif_token_restored", downtime="2 ч 15 мин"))


@router.callback_query(F.data == "test:token_refreshed")
async def cb_test_token_refreshed(query: CallbackQuery, fixer) -> None:
    """Образец: сессия продлена по refresh-cookie, бот не ослеп."""
    l10n = fixer.l10n
    await _show_sample(query, fixer, "test:token_refreshed", l10n("notif_token_refreshed"))
