"""Тесты билдеров TG-панели Fixer (меню, разделы) — чистые функции без сети."""
from types import SimpleNamespace

from fixer.tg.handlers.autoresponse import build_commands_list
from fixer.tg.handlers.common import PAGE_SIZE, paginate, pager_row
from fixer.tg.handlers.menu import MODULE_NAMES, build_main_menu, build_toggles_menu
from fixer.tg.handlers.notifications import NOTIFICATION_KEYS, build_notifications_menu
from fixer.tg.handlers.plugins_panel import build_plugins_menu

from fixer_helpers import make_fixer


def all_callback_data(markup) -> list[str]:
    return [button.callback_data for row in markup.inline_keyboard for button in row]


def test_main_menu_contains_status_and_sections():
    fixer = make_fixer()
    text, markup = build_main_menu(fixer)
    assert "seller" in text and "100" in text  # аккаунт и баланс
    callbacks = all_callback_data(markup)
    assert "Online" in text  # строка подключения
    # Тумблеры модулей и разделы ЧС/быстрых ответов/уведомлений — в «Настройках».
    assert not any(cb.startswith("mod:") for cb in callbacks)
    for section in ("chats", "dw", "it", "last_deals", "ad", "wd", "up", "pl", "st", "sys"):
        assert section in callbacks
    assert "bl" not in callbacks and "pf" not in callbacks


def test_menu_layout_autodelivery_main_blacklist_settings():
    """Автовыдача — в главном меню рядом с выводом, «Модули» вместо «Плагинов»; ЧС — в «Настройках»
    на месте автовыдачи, в ряду профиля — «Обновить токен», все ряды по две; «Назад» ведёт куда надо."""
    from fixer.tg.handlers.autodelivery import build_stocks_list
    from fixer.tg.handlers.blacklist_panel import build_blacklist_menu
    from fixer.tg.handlers.system import build_system_menu

    fixer = make_fixer()
    _, markup = build_main_menu(fixer)
    rows = [[b.callback_data for b in row] for row in markup.inline_keyboard]
    assert ["ad", "wd"] in rows
    assert "🧩 Модули" in [b.text for row in markup.inline_keyboard for b in row]
    _, markup = build_system_menu(fixer)
    rows = [[b.callback_data for b in row] for row in markup.inline_keyboard]
    assert rows[0] == ["gl", "bl"] and ["pf", "tok:update"] in rows
    assert all(len(row) == 2 for row in rows[:-1]) and "ad" not in sum(rows, [])
    _, markup = build_blacklist_menu(fixer)
    assert [b.callback_data for b in markup.inline_keyboard[-1]] == ["sys", "menu"]
    _, markup = build_stocks_list(fixer)
    assert [b.callback_data for b in markup.inline_keyboard[-1]] == ["menu"]


def test_main_menu_button_order():
    """Ряды: «Автоподнятие»+«Модули», «Статистика»+«Настройки»; «Сводки сейчас» нет."""
    _, markup = build_main_menu(make_fixer())
    rows = [[b.callback_data for b in row] for row in markup.inline_keyboard]
    assert ["up", "pl"] in rows and ["st", "sys"] in rows
    assert "digest:now" not in [cb for row in rows for cb in row]


def test_settings_menu_close_is_last_and_red():
    from fixer.tg.handlers.system import build_system_menu
    _, markup = build_system_menu(make_fixer())
    rows = [[b.callback_data for b in row] for row in markup.inline_keyboard]
    assert ["sys:update", "px:menu"] in rows and ["sys:clear_confirm", "close"] in rows
    close = next(b for row in markup.inline_keyboard for b in row if b.callback_data == "close")
    assert close.text.startswith("❌")


def test_toggles_menu_contains_all_modules():
    fixer = make_fixer()
    text, markup = build_toggles_menu(fixer)
    callbacks = all_callback_data(markup)
    for name in MODULE_NAMES:
        assert f"mod:{name}" in callbacks
    assert "greeting" not in MODULE_NAMES and "gl:greet" not in callbacks
    assert "menu" in callbacks  # кнопка «Главное меню»


def test_paginate_clamps_and_slices():
    items = list(range(25))
    page_items, page, total_pages, start = paginate(items, 0)
    assert page_items == list(range(10)) and total_pages == 3 and start == 0
    page_items, page, total_pages, start = paginate(items, 2)
    assert page_items == [20, 21, 22, 23, 24] and start == 20
    # Выход за границы зажимается.
    page_items, page, _, _ = paginate(items, 99)
    assert page == 2 and page_items[-1] == 24
    page_items, page, total_pages, _ = paginate([], 5)
    assert page_items == [] and page == 0 and total_pages == 1


def test_pager_row_only_when_needed():
    assert pager_row("x:p", 0, 1) == []
    row = pager_row("x:p", 1, 3)
    assert [b.callback_data for b in row] == ["x:p:0", "noop", "x:p:2"]
    assert row[1].text == "2/3"


def test_module_names_match_settings_fields():
    fixer = make_fixer()
    for name in MODULE_NAMES:
        assert hasattr(fixer.settings.modules, name)


def test_commands_list():
    fixer = make_fixer()
    fixer.autoresponse_config.commands["!цена"] = "100"
    text, markup = build_commands_list(fixer)
    assert "!цена" in text
    assert "ar:v:0" in all_callback_data(markup)


def test_notifications_menu_covers_all_toggles():
    fixer = make_fixer()
    text, markup = build_notifications_menu(fixer)
    callbacks = all_callback_data(markup)
    for key in NOTIFICATION_KEYS:
        assert f"nt:t:{key}" in callbacks
    # У каждого тумблера есть строка в локали.
    for key in NOTIFICATION_KEYS:
        assert fixer.l10n(f"nt_{key}") != f"nt_{key}"


def test_plugins_menu_empty():
    fixer = make_fixer()
    text, markup = build_plugins_menu(fixer)
    assert "pl:install" in all_callback_data(markup)


def test_plugins_menu_has_toggle_and_delete_buttons():
    from playerokapi.plugins import PluginInfo

    fixer = make_fixer()
    fixer.plugin_manager.plugins["uuid-1"] = PluginInfo(
        uuid="uuid-1", name="Мой плагин", version="1.0", description=None,
        credits=None, path="plugins/my.py", module=None,
    )
    text, markup = build_plugins_menu(fixer)
    callbacks = all_callback_data(markup)
    # В списке — меню плагина и быстрый тумблер; удаление — внутри меню плагина.
    assert "pl:menu:0" in callbacks and "pl:t:0" in callbacks
    from fixer.tg.handlers.plugins_panel import build_plugin_menu
    _, plugin_markup = build_plugin_menu(fixer, 0)
    assert "pl:d:0" in all_callback_data(plugin_markup)


def test_system_menu_has_all_buttons():
    from fixer.tg.handlers.system import build_system_menu

    fixer = make_fixer()
    fixer.playerok_connected = False
    text, markup = build_system_menu(fixer)
    callbacks = all_callback_data(markup)
    for callback in ("sys:logs", "bk", "sys:update", "sys:connect_playerok",
                     "sys:tests", "sys:clear_confirm", "px:menu", "close"):
        assert callback in callbacks
    # «Перезапустить» заменена кнопкой «Обновить с GitHub», «Выключить» убрана.
    assert "sys:restart" not in callbacks and "sys:off" not in callbacks


def test_locales_have_same_keys():
    from fixer.locales import en, ru
    assert set(ru.STRINGS) == set(en.STRINGS)


def test_locales_have_same_placeholders():
    """Подстановки {…} в ru и en совпадают — иначе в одном из языков уведомление
    придёт сырым шаблоном (как было с сообщениями поддержки)."""
    import string
    from fixer.locales import en, ru

    def placeholders(text):
        return {field for _, field, _, _ in string.Formatter().parse(text) if field}

    for key in ru.STRINGS:
        assert placeholders(ru.STRINGS[key]) == placeholders(en.STRINGS[key]), key


def test_no_blank_line_before_separator():
    """Перед линией ━━━ нигде нет пустой строки (ни в ru, ни в en)."""
    from fixer.locales import en, ru
    for strings in (ru.STRINGS, en.STRINGS):
        offenders = [key for key, text in strings.items() if "\n\n━" in text]
        assert not offenders, offenders


def test_started_text_lists_toggles_in_russian():
    """В «FixerPlayerok запущен» — включённые переключатели по-русски, не digest/night."""
    import asyncio
    from types import SimpleNamespace

    from fixer.tg.notifications import Notifier

    fixer = make_fixer()
    fixer.settings.modules.autodelivery = False
    fixer.settings.modules.digest = True
    fixer.settings.modules.night = True
    fixer.settings.modules.online = False
    sent = []

    class Bot:
        async def send_message(self, chat_id, text, reply_markup=None, **_):
            sent.append(text)
            return SimpleNamespace(message_id=1, chat=SimpleNamespace(id=chat_id))

    fixer.account = SimpleNamespace(username="Bez Limit", profile=None)
    notifier = Notifier(fixer, Bot(), SimpleNamespace(all_ids={1}))
    asyncio.run(notifier.notify_started(missed_deals=[]))
    assert "🎛 Включено: Сводка дня, Ночное сообщение" in sent[0]
    assert "digest" not in sent[0] and "Модули" not in sent[0]
