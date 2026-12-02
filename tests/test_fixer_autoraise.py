"""«⬆️ Автоподнятие»: окна день/ночь и лимиты, режим по позиции и по интервалу, экран, ввод."""
from __future__ import annotations

import asyncio
import datetime
import time
from types import SimpleNamespace as N

import pytest

from fixer import autoraise as ar
from fixer.settings import AutoRaiseSettings
from fixer.tg.handlers import autoraise as ui
from fixer_helpers import make_fixer

D = datetime.datetime


def cfg(**kw):
    return AutoRaiseSettings(**kw)


# ----------------------------------------------------------------------
# Время
# ----------------------------------------------------------------------

def test_night_window_crosses_midnight():
    c = cfg(night_enabled=True, night_from="23:00", night_to="08:00", day_limit=300, night_limit=100)
    assert ar.is_night(c, D(2026, 10, 22, 23, 30)) and ar.is_night(c, D(2026, 10, 23, 7, 59))
    assert not ar.is_night(c, D(2026, 10, 23, 8, 0))
    w = ar.current_window(c, D(2026, 10, 23, 2, 0))
    assert (w.kind, w.start, w.end, w.limit) == ("night", D(2026, 10, 22, 23, 0), D(2026, 10, 23, 8, 0), 100)
    w = ar.current_window(c, D(2026, 10, 23, 12, 0))
    assert (w.kind, w.start, w.end, w.limit) == ("day", D(2026, 10, 23, 8, 0), D(2026, 10, 23, 23, 0), 300)


def test_without_night_window_is_calendar_day():
    w = ar.current_window(cfg(day_limit=50), D(2026, 10, 23, 2, 0))
    assert (w.kind, w.start, w.limit) == ("all", D(2026, 10, 23, 0, 0), 50)


def test_night_values_replace_day_values():
    c = cfg(night_enabled=True, position=10, night_position=25, interval=3600, night_interval=14400)
    assert ar.target_position(c, D(2026, 10, 23, 1, 0)) == 25 and ar.target_position(c, D(2026, 10, 23, 12, 0)) == 10
    assert ar.current_interval(c, D(2026, 10, 23, 1, 0)) == 14400


def test_old_config_section_still_loads():
    c = AutoRaiseSettings.model_validate({"interval": 14400, "min_balance_reserve": 50})
    assert c.interval == 14400 and c.min_balance_reserve == 50 and c.mode == "position" and c.items == []


# ----------------------------------------------------------------------
# Поднятие (на фейковом аккаунте)
# ----------------------------------------------------------------------

class Account:
    def __init__(self, positions: dict, price=13, available=1000, premium=True):
        self.positions, self.price = positions, price
        self.raised: list[str] = []
        self.profile = N(balance=N(available=available))
        self.premium = premium

    def get_item(self, item_id):
        return N(id=item_id, name=f"Лот {item_id}", price=500, keep_in_sale=True,
                 status=N(name="APPROVED"), priority=N(name="PREMIUM" if self.premium else "DEFAULT"),
                 sequence=self.positions.get(item_id), priority_position=None)

    def get_item_priority_statuses(self, item_id, price):
        return [N(id="free", price=0, type=N(name="DEFAULT")), N(id="prem", price=self.price, type=N(name="PREMIUM"))]

    def get_balance(self):
        return self.profile.balance

    def increase_item_priority_status(self, item_id, status_id, keep_in_sale=None):
        assert status_id == "prem" and keep_in_sale is True
        self.raised.append(item_id)
        self.positions[item_id] = 1


class Notifier:
    def __init__(self):
        self.calls = []

    async def notify_item_raised(self, **kw):
        self.calls.append(("raised", kw))

    async def notify_raise_limit(self, **kw):
        self.calls.append(("limit", kw))

    async def notify_raise_no_balance(self, **kw):
        self.calls.append(("balance", kw))

    async def notify_error(self, text):
        self.calls.append(("error", text))


@pytest.fixture(autouse=True)
def no_gap(monkeypatch):
    monkeypatch.setattr(ar, "REQUEST_GAP", 0)


def make(account, **settings):
    fixer = make_fixer()
    fixer.account = account
    fixer.notifier = Notifier()
    fixer.settings.modules.autoraise = True
    for key, value in settings.items():
        setattr(fixer.settings.autoraise, key, value)
    fixer.autoraise = ar.AutoRaise(fixer, state_file=None)
    return fixer


def run(coro):
    return asyncio.run(coro)


def test_position_mode_needs_streak_then_raises_and_notifies():
    acc = Account({"a": 14, "b": 3})
    fixer = make(acc, items=["a", "b"], position=10, streak=2, day_limit=300)
    s = fixer.autoraise
    run(s.check_positions())
    assert acc.raised == [] and s.state["positions"]["a"]["streak"] == 1
    run(s.check_positions())
    assert acc.raised == ["a"] and s.state["positions"]["a"]["pos"] == 1
    kind, kw = fixer.notifier.calls[0]
    assert kind == "raised" and kw["before"] == 14 and kw["spent"] == 13 and kw["total"] == 13 and kw["limit"] == 300


def test_streak_one_raises_immediately_and_cooldown_blocks_repeat():
    acc = Account({"a": 30})
    fixer = make(acc, items=["a"], position=10, streak=1, cooldown=600)
    run(fixer.autoraise.check_positions())
    acc.positions["a"] = 30  # снова упал
    run(fixer.autoraise.check_positions())
    assert acc.raised == ["a"]  # второй раз — кулдаун


def test_limit_stops_spending_and_notifies_once():
    acc = Account({"a": 30, "b": 30}, price=13)
    fixer = make(acc, items=["a", "b"], streak=1, cooldown=0, day_limit=20)
    run(fixer.autoraise.check_positions())
    assert acc.raised == ["a"]
    acc.positions["a"] = 30
    run(fixer.autoraise.check_positions())
    limits = [c for c in fixer.notifier.calls if c[0] == "limit"]
    assert acc.raised == ["a"] and len(limits) == 1 and limits[0][1]["spent"] == 13


def test_reserve_and_balance():
    acc = Account({"a": 30}, price=13, available=60)
    fixer = make(acc, items=["a"], streak=1, min_balance_reserve=50)
    run(fixer.autoraise.check_positions())
    assert acc.raised == [] and fixer.notifier.calls[0][0] == "balance"


def test_regular_item_never_raised():
    acc = Account({"a": 30}, premium=False)
    fixer = make(acc, items=["a"], streak=1)
    run(fixer.autoraise.check_positions())
    assert acc.raised == [] and fixer.autoraise.state["positions"]["a"]["note"] == "not_premium"


def test_interval_mode_counts_from_enabling():
    acc = Account({"a": 5, "b": 50})
    fixer = make(acc, items=["a", "b"], mode="interval", interval=3600)
    s = fixer.autoraise
    run(s.tick())
    assert acc.raised == [] and s.state["last_interval_run"]  # отсчёт начался, ничего не куплено
    s.state["last_interval_run"] = time.time() - 3601
    run(s.tick())
    assert acc.raised == ["a", "b"]


def test_disabled_or_no_items_does_nothing():
    acc = Account({"a": 30})
    fixer = make(acc, items=[], streak=1)
    run(fixer.autoraise.tick())
    fixer.settings.autoraise.items = ["a"]
    fixer.settings.modules.autoraise = False
    run(fixer.autoraise.tick())
    assert acc.raised == []


def test_state_survives_restart(tmp_path):
    acc = Account({"a": 30})
    fixer = make(acc, items=["a"], streak=1, day_limit=100)
    fixer.autoraise = ar.AutoRaise(fixer, state_file=str(tmp_path / "s.json"))
    run(fixer.autoraise.check_positions())
    again = ar.AutoRaise(fixer, state_file=str(tmp_path / "s.json"))
    assert again.spent_in(again.window()) == 13 and "a" in again.state["last_raised"]


# ----------------------------------------------------------------------
# Экран и ввод
# ----------------------------------------------------------------------

def test_screen_position_mode():
    acc = Account({"a": 14})
    fixer = make(acc, items=["a"], position=10, streak=2, day_limit=300)
    fixer.autoraise.state["positions"]["a"] = {"name": "GoLand навсегда", "pos": 14, "streak": 1}
    text, markup = ui.build_screen(fixer, D(2026, 10, 22, 12, 0))
    assert "\n\n━" not in text
    assert "держать в топ-<b>10</b>" in text and "GoLand навсегда — 14 место ⬆️ (1 из 2)" in text
    assert text.splitlines()[:6] == [
        "🤖 <b>Автоподнятие</b> 🟢 Включено · 🕒 Сутки",
        "📊 Режим: по позиции — держать в топ-<b>10</b>",
        "⏱️ Проверка: раз в 4 мин",
        "🕒 Кулдаун: 10 мин",
        "🔁 Проверок подряд: 2",
        "💸 Потрачено сегодня: <b>0 ₽</b> | Лимит 300 ₽",
    ]
    rows = [[b.callback_data for b in row] for row in markup.inline_keyboard]
    assert rows[0] == ["up:on", "up:mode"] and ["up:in:chk", "up:in:pos"] in rows
    assert ["up:in:cd", "up:streak"] in rows and rows[-1] == ["menu"]  # из главного меню
    assert "up:in:nf" not in sum(rows, [])  # ночь выключена — её кнопок нет


def test_screen_interval_and_night_buttons():
    fixer = make(Account({}), items=[], mode="interval", night_enabled=True)
    text, markup = ui.build_screen(fixer, D(2026, 10, 22, 12, 0))
    rows = [[b.callback_data for b in row] for row in markup.inline_keyboard]
    assert ["up:in:int"] in rows and ["up:in:nf", "up:in:nt"] in rows and ["up:in:nint", "up:in:nl"] in rows
    assert "up:in:pos" not in sum(rows, [])
    assert "Лоты не отмечены" in text


@pytest.mark.parametrize("key, raw, value, error", [
    ("pos", "12", 12, None),
    ("pos", "0", None, "up_err_range"),
    ("chk", "2", 120, None),
    ("cd", "0", 0, None),
    ("int", "90", 5400, None),
    ("dl", "300 ₽", 300, None),
    ("dl", "abc", None, "up_err_number"),
    ("nf", "23.30", "23:30", None),
    ("nt", "25:00", None, "up_err_time"),
])
def test_parse_value(key, raw, value, error):
    assert ui.parse_value(key, raw) == (value, error)


class FakeState:
    def __init__(self, data):
        self.data, self.cleared = dict(data), False

    async def get_data(self):
        return dict(self.data)

    async def clear(self):
        self.cleared = True
        self.data = {}


class Bot:
    def __init__(self):
        self.edits = []

    async def edit_message_text(self, text, chat_id=None, message_id=None, reply_markup=None, **_):
        self.edits.append(text)


class Msg:
    def __init__(self, text):
        self.text, self.deleted, self.bot, self.chat = text, False, Bot(), N(id=1)
        self.from_user = N(id=1)

    async def delete(self):
        self.deleted = True


def test_input_saves_and_deletes_message(monkeypatch):
    saved = []
    monkeypatch.setattr(ui, "save_main_settings", lambda s: saved.append(s))
    fixer = make(Account({}), items=[])
    msg = Msg("15")
    state = FakeState({"field": "pos", "panel": [1, 5]})
    asyncio.run(ui.on_input(msg, state, fixer))
    assert msg.deleted and fixer.settings.autoraise.position == 15 and saved and state.cleared
    assert "топ-<b>15</b>" in msg.bot.edits[-1]


def test_bad_input_shows_error_and_keeps_waiting(monkeypatch):
    monkeypatch.setattr(ui, "save_main_settings", lambda s: pytest.fail("сохранять нечего"))
    fixer = make(Account({}), items=[])
    msg = Msg("сто")
    state = FakeState({"field": "pos", "panel": [1, 5]})
    asyncio.run(ui.on_input(msg, state, fixer))
    assert msg.deleted and not state.cleared and "⚠️ Нужно целое число." in msg.bot.edits[-1]


def test_lots_screen_only_active_premium_and_lost_marked():
    l10n = make_fixer().l10n
    lots = [("a", "Премиум A", True, True), ("b", "Обычный", False, True), ("c", "Снятый премиум", True, False)]
    text, markup = ui.build_lots_screen(l10n, lots, ["a", "c"], 0, {"c": "Снятый премиум"})
    buttons = [b.text for row in markup.inline_keyboard for b in row]
    assert "✅ Премиум A" in buttons and "✅ Снятый премиум ⚠️" in buttons
    assert not any("Обычный" in b for b in buttons) and "Обычных лотов не показано: 1" in text


def test_lots_loaded_in_pages_of_24_like_items_section():
    """Страница в 100 лотов давала 403 — список «🛍 Лоты» не открывался."""
    asked = []

    def get_my_items(statuses, count, cursor=None):
        asked.append((tuple(s.name for s in statuses), count, cursor))
        if count > 24:
            raise RuntimeError("У вас нет доступа на выполнение данной операции")
        items = [N(id=f"i{n}", name=f"Лот {n}", priority=N(name="PREMIUM"), status=N(name="APPROVED"))
                 for n in range(3)]
        return N(items=items, page_info=N(has_next_page=False, end_cursor=None))

    fixer = make(Account({}), items=[])
    fixer.account.get_my_items = get_my_items
    lots = asyncio.run(ui._load_lots(fixer))
    assert [lot[0] for lot in lots] == ["i0", "i1", "i2"] and all(lot[2] and lot[3] for lot in lots)
    assert asked == [(("APPROVED", "PENDING_MODERATION", "PENDING_APPROVAL"), 24, None)]


def test_input_screens_texts():
    fixer = make(Account({}), items=[], position=40, check_interval=120, cooldown=600)
    l10n = fixer.l10n
    text, _ = ui._input_screen(l10n, "pos", fixer)
    assert text == ("🤖 <b>Автоподнятие</b>\n━━━━━━━━━━━━━━━━━━━\n"
                    "Место, ниже которого лот поднимается (от 1 до 500).\nСейчас: <b>40</b>")
    assert ui._input_screen(l10n, "chk", fixer)[0].endswith(
        "Как часто проверять места (в минутах от 1 до 1440).\nСейчас: <b>2 мин</b>")
    assert ui._input_screen(l10n, "cd", fixer)[0].endswith(
        "Не поднимать один лот чаще, чем раз в N минут.\nОт 0 до 10080; 0 — без кулдауна.\nСейчас: <b>10 мин</b>")
    assert ui._input_screen(l10n, "dl", fixer)[0].endswith("Сейчас: <b>без лимита</b>")


def test_long_lot_names_not_cut_by_bot():
    l10n = make_fixer().l10n
    name = "🐘 PhpStorm — Лицензия навсегда | Lifetime [Автовыдача 24/7]"
    _, markup = ui.build_lots_screen(l10n, [("a", name, True, True)], [], 0)
    assert markup.inline_keyboard[0][0].text == "▫️ " + name


def test_refresh_button_updates_places_without_raising_or_streak():
    acc = Account({"a": 7})
    fixer = make(acc, items=["a"], position=5, streak=1)
    s = fixer.autoraise
    s.state["positions"]["a"] = {"name": "Лот a", "pos": 2, "streak": 0}
    run(s.refresh_positions())
    entry = s.state["positions"]["a"]
    assert entry["pos"] == 7 and entry["streak"] == 0 and acc.raised == [] and s.state["last_check"] == 0
    text, markup = ui.build_screen(fixer, D(2026, 10, 22, 12, 0))
    assert "7 место ⬆️" in text and "проверено в" in text
    assert ["up:l:0", "up:r"] in [[b.callback_data for b in row] for row in markup.inline_keyboard]


# ----------------------------------------------------------------------
# Настройки отдельных лотов: модель и сохранение
# ----------------------------------------------------------------------

def test_first_setup_copies_common_settings_then_lot_is_independent():
    fixer = make(Account({}), items=["a"], position=20, check_interval=120, cooldown=300, day_limit=100)
    c = fixer.settings.autoraise
    assert not fixer.autoraise.has_own("a") and c.for_lot("a") is c
    lot = c.ensure_lot("a")
    assert (lot.position, lot.check_interval, lot.cooldown, lot.day_limit) == (20, 120, 300, 100)
    assert "items" not in lot.model_dump() and c.ensure_lot("a") is lot  # повторно — та же копия
    c.position = 30
    assert lot.position == 20 and c.for_lot("a") is lot  # дальше лот независим
    c.drop_lot("a")
    assert not fixer.autoraise.has_own("a") and c.for_lot("a") is c


def test_lot_settings_survive_save_and_load(tmp_path):
    from fixer.settings import load_main_settings, save_main_settings
    fixer = make(Account({}), items=["it-1"], position=20)
    lot = fixer.settings.autoraise.ensure_lot("it-1")
    lot.mode, lot.position, lot.night_enabled = "interval", 7, True
    fixer.settings.autoraise.ensure_lot("it-2")  # ничего не меняли — всё равно «свои»
    path = str(tmp_path / "main.toml")
    save_main_settings(fixer.settings, path)
    loaded = load_main_settings(path).autoraise
    assert loaded.position == 20 and loaded.items == ["it-1"]
    assert (loaded.lots["it-1"].mode, loaded.lots["it-1"].position, loaded.lots["it-1"].night_enabled) == \
        ("interval", 7, True)
    assert "it-2" in loaded.lots


def test_unmarking_lot_keeps_its_own_settings():
    fixer = make(Account({}), items=[])
    s = fixer.autoraise
    s.set_marked("a", "Лот a", True)
    fixer.settings.autoraise.ensure_lot("a").position = 3
    s.set_marked("a", None, False)
    assert "a" not in fixer.settings.autoraise.items and fixer.settings.autoraise.lots["a"].position == 3


# ----------------------------------------------------------------------
# Настройки отдельных лотов: логика поднятия
# ----------------------------------------------------------------------

class SpyAccount(Account):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fetched: list[str] = []

    def get_item(self, item_id):
        self.fetched.append(item_id)
        return super().get_item(item_id)


def test_each_lot_uses_its_own_position_and_streak():
    acc = Account({"a": 7, "b": 7})
    fixer = make(acc, items=["a", "b"], position=10, streak=2, cooldown=0)
    lot = fixer.settings.autoraise.ensure_lot("a")
    lot.position, lot.streak = 5, 1
    run(fixer.autoraise.check_positions())
    assert acc.raised == ["a"]  # у «a» место 7 ниже его порога 5, серия 1
    assert fixer.autoraise.state["positions"]["b"]["streak"] == 0  # у «b» 7 в пределах общих 10


def test_each_lot_has_its_own_cooldown():
    acc = Account({"a": 30, "b": 30})
    fixer = make(acc, items=["a", "b"], streak=1, cooldown=600)
    fixer.settings.autoraise.ensure_lot("a").cooldown = 0
    run(fixer.autoraise.check_positions())
    acc.positions.update(a=30, b=30)
    run(fixer.autoraise.check_positions())
    assert acc.raised == ["a", "b", "a"]  # «a» без кулдауна поднимается снова, «b» ждёт


def test_tick_checks_each_lot_on_its_own_schedule():
    acc = SpyAccount({"a": 3, "b": 3})
    fixer = make(acc, items=["a", "b"], check_interval=240)
    fixer.settings.autoraise.ensure_lot("a").check_interval = 60
    s = fixer.autoraise
    t = time.time()
    s.state["positions"] = {"a": {"streak": 0, "scan_at": t - 100}, "b": {"streak": 0, "scan_at": t - 100}}
    run(s.tick())
    assert acc.fetched == ["a"]  # у «a» проверка раз в минуту (прошло 100 с), у «b» раз в 4 минуты


def test_frequent_checks_of_own_lot_do_not_starve_lot_with_old_state():
    """Состояние от прошлой версии: у «b» нет `scan_at`, срок идёт от общего `last_check`.
    Частые проверки «a» (свои настройки) общий отсчёт сдвигать не должны."""
    acc = SpyAccount({"a": 3, "b": 3})
    fixer = make(acc, items=["a", "b"], check_interval=240)
    fixer.settings.autoraise.ensure_lot("a").check_interval = 60
    s = fixer.autoraise
    t = time.time()
    s.state["last_check"] = t - 200  # общая проверка была 200 с назад — «b» ещё рано (нужно 240)
    s.state["positions"] = {"a": {"streak": 0, "scan_at": t - 100}}
    run(s.tick())
    assert acc.fetched == ["a"]  # проверили только «a»
    # Прошло ещё 50 с: «a» снова пора, а «b» — уже 250 с с общей проверки, ему тоже пора.
    acc.fetched.clear()
    s.state["last_check"] -= 50
    s.state["positions"]["a"]["scan_at"] = t - 100
    run(s.tick())
    assert acc.fetched == ["a", "b"]


def test_lots_in_different_modes_do_not_interfere():
    acc = SpyAccount({"a": 50, "b": 50})
    fixer = make(acc, items=["a", "b"], position=10, streak=1, cooldown=0)  # общий режим — по позиции
    lot = fixer.settings.autoraise.ensure_lot("a")
    lot.mode, lot.interval = "interval", 3600
    s = fixer.autoraise
    t = time.time()
    s.state["positions"] = {"a": {"streak": 0, "interval_at": t - 3601}, "b": {"streak": 0, "scan_at": t}}
    run(s.tick())
    assert acc.raised == ["a"] and acc.fetched == ["a"]  # «a» — по интервалу; «b» ещё не пора проверять


def test_own_interval_lot_starts_its_clock_and_does_not_pay_immediately():
    acc = Account({"a": 50})
    fixer = make(acc, items=["a"])
    fixer.settings.autoraise.ensure_lot("a").mode = "interval"
    s = fixer.autoraise
    s.state["last_interval_run"] = time.time() - 10**6  # общий отсчёт давно истёк — лота он не касается
    run(s.tick())
    assert acc.raised == [] and s.state["positions"]["a"]["interval_at"]


def test_enabling_module_restarts_interval_clocks_so_nothing_is_paid_at_once():
    acc = Account({"a": 50, "b": 50})
    fixer = make(acc, items=["a", "b"], mode="interval", interval=3600)
    fixer.settings.autoraise.ensure_lot("b")
    s = fixer.autoraise
    old = time.time() - 10**6
    s.state["last_interval_run"] = old
    s.state["positions"] = {"a": {"streak": 0}, "b": {"streak": 0, "interval_at": old}}
    s.restart_clocks()
    run(s.tick())
    assert acc.raised == []


def test_common_force_check_skips_lots_with_own_settings():
    fixer = make(Account({}), items=["a", "b"])
    fixer.settings.autoraise.ensure_lot("b")
    s = fixer.autoraise
    t = time.time()
    s.state["positions"] = {"a": {"streak": 0, "scan_at": t}, "b": {"streak": 0, "scan_at": t}}
    s.force_check()
    assert s.state["positions"]["a"]["scan_at"] == 0 and s.state["positions"]["b"]["scan_at"] == t
    s.force_check("b")
    assert s.state["positions"]["b"]["scan_at"] == 0


def test_lot_limit_counts_only_that_lot_and_names_it_in_notification():
    acc = Account({"a": 30, "b": 30}, price=13)
    fixer = make(acc, items=["a", "b"], streak=1, cooldown=0)
    fixer.settings.autoraise.ensure_lot("a").day_limit = 20
    s = fixer.autoraise
    run(s.check_positions())  # оба подняты: 13 ₽ и 13 ₽
    assert acc.raised == ["a", "b"]
    acc.positions.update(a=30, b=30)
    run(s.check_positions())  # у «a» лимит 20, 13 уже потрачено; у «b» лимита нет
    assert acc.raised == ["a", "b", "b"]
    limits = [c for c in fixer.notifier.calls if c[0] == "limit"]
    assert len(limits) == 1
    kw = limits[0][1]
    assert kw["limit"] == 20 and kw["spent"] == 13 and kw["item"] == "Лот a"


def test_common_limit_is_a_ceiling_for_lots_with_own_limit():
    acc = Account({"a": 30, "b": 30}, price=13)
    fixer = make(acc, items=["a", "b"], streak=1, cooldown=0, day_limit=20)
    fixer.settings.autoraise.ensure_lot("a").day_limit = 0  # у «a» своего лимита нет, но общий — потолок
    run(fixer.autoraise.check_positions())
    assert acc.raised == ["a"]  # на «b» общие 20 ₽ уже не хватает
    limits = [c for c in fixer.notifier.calls if c[0] == "limit"]
    assert len(limits) == 1 and limits[0][1]["limit"] == 20 and "item" not in limits[0][1]


def test_common_reserve_protects_balance_even_if_lot_reserve_is_lower():
    acc = Account({"a": 30}, price=13, available=60)
    fixer = make(acc, items=["a"], streak=1, min_balance_reserve=50)
    fixer.settings.autoraise.ensure_lot("a").min_balance_reserve = 0
    run(fixer.autoraise.check_positions())
    assert acc.raised == [] and fixer.notifier.calls[0][0] == "balance"


def test_lot_reserve_can_be_higher_than_common():
    acc = Account({"a": 30}, price=13, available=60)
    fixer = make(acc, items=["a"], streak=1, min_balance_reserve=0)
    fixer.settings.autoraise.ensure_lot("a").min_balance_reserve = 50
    run(fixer.autoraise.check_positions())
    assert acc.raised == [] and fixer.notifier.calls[0][0] == "balance"


# ----------------------------------------------------------------------
# Экран лота и его обработчики
# ----------------------------------------------------------------------

def _rows(markup):
    return [[b.callback_data for b in row] for row in markup.inline_keyboard]


def test_lot_screen_common_settings_then_own_settings():
    fixer = make(Account({}), items=["a"], position=12)
    ui._lot_info["a"] = ("GoLand навсегда", True, True)
    text, markup = ui.build_lot_screen(fixer, "a", now=D(2026, 10, 22, 12, 0))
    rows = _rows(markup)
    assert text.splitlines()[0] == "🤖 <b>Автоподнятие лота</b> 🟢 Включено · 🕒 Сутки"
    assert "🎁 GoLand навсегда" in text and "Настройки: общие" in text and "топ-<b>12</b>" in text
    assert rows[0] == ["ul:on:a"] and ["ul:mode:a"] in rows and ["ul:in:chk:a", "ul:in:pos:a"] in rows
    assert ["ul:in:cd:a", "ul:streak:a"] in rows and "ul:drop:a" not in sum(rows, [])
    assert rows[-1] == ["it:v:a", "menu"]  # «Назад» — в карточку товара
    fixer.settings.autoraise.ensure_lot("a")
    text, markup = ui.build_lot_screen(fixer, "a", back="up:l:2", now=D(2026, 10, 22, 12, 0))
    rows = _rows(markup)
    assert "Настройки: свои" in text and ["ul:drop:a"] in rows and rows[-1] == ["up:l:2", "menu"]


def test_lot_screen_uses_lot_values_not_common_ones():
    fixer = make(Account({}), items=["a"], position=10, day_limit=0)
    lot = fixer.settings.autoraise.ensure_lot("a")
    lot.position, lot.day_limit, lot.night_enabled = 4, 50, True
    ui._lot_info["a"] = ("Лот a", True, True)
    text, markup = ui.build_lot_screen(fixer, "a", now=D(2026, 10, 22, 12, 0))
    buttons = [b.text for row in markup.inline_keyboard for b in row]
    assert "держать в топ-<b>4</b>" in text and "📊 Место: 4" in buttons
    assert "☀️ Лимит днём: 50 ₽" in buttons and any(c == "ul:in:nf:a" for c in sum(_rows(markup), []))


def test_lot_screen_warns_about_regular_lot_and_switched_off_module():
    fixer = make(Account({}), items=[])
    ui._lot_info["r"] = ("Обычный", False, True)
    text, markup = ui.build_lot_screen(fixer, "r")
    assert "не премиум" in text and "🔴 Выключено" in text.splitlines()[0]
    fixer.settings.autoraise.items = ["r"]
    fixer.settings.modules.autoraise = False
    text, _ = ui.build_lot_screen(fixer, "r")
    assert "выключено в общих настройках" in text


def test_common_screen_marks_lots_with_own_settings_and_uses_their_status():
    fixer = make(Account({"a": 14}), items=["a"], position=10, streak=2)
    fixer.settings.autoraise.ensure_lot("a").position = 20  # у лота свой порог: 14 — в норме
    fixer.autoraise.state["positions"]["a"] = {"name": "GoLand", "pos": 14, "streak": 1}
    text, _ = ui.build_screen(fixer, D(2026, 10, 22, 12, 0))
    assert "• GoLand 🛠 — 14 место ✅" in text


def test_lots_list_has_settings_button_per_lot():
    l10n = make_fixer().l10n
    lots = [("a", "Лот A", True, True), ("b", "Лот B", True, True)]
    text, markup = ui.build_lots_screen(l10n, lots, ["a"], 0, own={"b"})
    assert _rows(markup)[:2] == [["up:t:a", "ul:w:0:a"], ["up:t:b", "ul:w:0:b"]]
    assert [b.text for b in markup.inline_keyboard[0]] == ["✅ Лот A", "⚙️"]
    assert markup.inline_keyboard[1][1].text == "🛠"
    assert "⚙️ — настройки автоподнятия" in text


def test_lot_input_copies_common_settings_on_first_edit(monkeypatch):
    saved = []
    monkeypatch.setattr(ui, "save_main_settings", lambda s: saved.append(s))
    fixer = make(Account({}), items=["a"], position=10, cooldown=300, day_limit=100)
    msg = Msg("15")
    state = FakeState({"field": "pos", "item_id": "a", "panel": [1, 5]})
    asyncio.run(ui.on_input(msg, state, fixer))
    c = fixer.settings.autoraise
    assert c.position == 10  # общие не тронуты
    lot = c.lots["a"]
    assert (lot.position, lot.cooldown, lot.day_limit) == (15, 300, 100) and saved and state.cleared
    assert msg.deleted and "топ-<b>15</b>" in msg.bot.edits[-1] and "Настройки: свои" in msg.bot.edits[-1]


def test_lot_bad_input_does_not_create_own_settings(monkeypatch):
    monkeypatch.setattr(ui, "save_main_settings", lambda s: pytest.fail("сохранять нечего"))
    fixer = make(Account({}), items=["a"])
    msg = Msg("сто")
    state = FakeState({"field": "pos", "item_id": "a", "panel": [1, 5]})
    asyncio.run(ui.on_input(msg, state, fixer))
    assert "a" not in fixer.settings.autoraise.lots and not state.cleared
    assert "⚠️ Нужно целое число." in msg.bot.edits[-1] and "Автоподнятие лота" in msg.bot.edits[-1]


def test_lot_input_screen_cancel_returns_to_lot_screen():
    fixer = make(Account({}), items=["a"], position=40)
    text, markup = ui._input_screen(fixer.l10n, "pos", fixer, "a")
    assert _rows(markup) == [["ul:s:a"]] and text.endswith("Сейчас: <b>40</b>")
    fixer.settings.autoraise.ensure_lot("a").position = 7
    assert ui._input_screen(fixer.l10n, "pos", fixer, "a")[0].endswith("Сейчас: <b>7</b>")  # значение лота


class Query:
    def __init__(self, data, user_id=1):
        self.data, self.from_user, self.alerts, self.edits = data, N(id=user_id), [], []
        self.message = N(edit_text=self._edit, photo=None)

    async def _edit(self, text, reply_markup=None, **_):
        self.edits.append((text, reply_markup))

    async def answer(self, text=None, show_alert=False, **_):
        self.alerts.append((text, show_alert))


def test_lot_toggle_marks_premium_lot_and_refuses_regular(monkeypatch):
    monkeypatch.setattr(ui, "save_main_settings", lambda s: None)
    fixer = make(Account({}), items=[])
    ui._lot_info["a"] = ("Лот a", True, True)
    ui._lot_info["r"] = ("Обычный", False, True)
    q = Query("ul:on:a")
    asyncio.run(ui.cb_lot_toggle(q, fixer))
    assert fixer.settings.autoraise.items == ["a"] and "🟢 Включено" in q.edits[-1][0]
    asyncio.run(ui.cb_lot_toggle(Query("ul:on:a"), fixer))
    assert fixer.settings.autoraise.items == []
    q = Query("ul:on:r")
    asyncio.run(ui.cb_lot_toggle(q, fixer))
    assert fixer.settings.autoraise.items == [] and q.alerts[-1][1] is True


def test_lot_mode_toggle_creates_own_settings_and_drop_returns_to_common(monkeypatch):
    monkeypatch.setattr(ui, "save_main_settings", lambda s: None)
    fixer = make(Account({}), items=["a"], mode="position")
    asyncio.run(ui.cb_lot_mode(Query("ul:mode:a"), fixer))
    c = fixer.settings.autoraise
    assert c.lots["a"].mode == "interval" and c.mode == "position"  # общий режим не тронут
    assert fixer.autoraise.state["positions"]["a"]["interval_at"]  # отсчёт интервала лота пошёл
    asyncio.run(ui.cb_lot_drop(Query("ul:drop:a"), fixer))
    assert "a" not in c.lots and fixer.autoraise.params("a") is c
    assert "interval_at" not in fixer.autoraise.state["positions"]["a"]


def test_lot_night_and_streak_buttons_edit_only_the_lot(monkeypatch):
    monkeypatch.setattr(ui, "save_main_settings", lambda s: None)
    fixer = make(Account({}), items=["a"], streak=2)
    asyncio.run(ui.cb_lot_night(Query("ul:night:a"), fixer))
    asyncio.run(ui.cb_lot_streak(Query("ul:streak:a"), fixer))
    c = fixer.settings.autoraise
    assert c.lots["a"].night_enabled is True and c.lots["a"].streak == 3
    assert c.night_enabled is False and c.streak == 2


def test_lot_open_remembers_where_back_leads(monkeypatch):
    fixer = make(Account({"a": 3}), items=["a"])
    st = FakeState({})
    q = Query("ul:w:2:a")
    asyncio.run(ui.cb_lot_open(q, fixer, st))
    assert _rows(q.edits[-1][1])[-1] == ["up:l:2", "menu"]  # из списка лотов — назад в список
    q = Query("ul:s:a")
    asyncio.run(ui.cb_lot_open(q, fixer, st))
    assert _rows(q.edits[-1][1])[-1] == ["up:l:2", "menu"]  # «показать снова» не меняет «Назад»
    q = Query("ul:v:a")
    asyncio.run(ui.cb_lot_open(q, fixer, st))
    assert _rows(q.edits[-1][1])[-1] == ["it:v:a", "menu"]  # из карточки — назад в карточку
    assert ui._lot_info["a"] == ("Лот a", True, True)
