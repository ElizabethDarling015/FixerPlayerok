"""Защита проверки истёкших лотов: чужие статусы, резкий скачок, второй подтверждающий проход.

Регрессия 16.12.2026: сайт под деплоем вернул под запрос EXPIRED лоты в чужих статусах —
бот разослал ложные «⌛ Лот снят» по всем товарам, включая давно снятые.
"""
from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import pytest

from playerokapi.common.enums import ItemStatuses

from fixer.modules import showcase as showcase_module
from fixer.modules.showcase import ShowcaseModule

from fixer_helpers import make_fixer


class RecordingNotifier:
    def __init__(self):
        self.expired = []
        self.warnings = []

    async def notify_item_expired(self, item):
        self.expired.append(item.id)

    async def notify_warning(self, text):
        self.warnings.append(text)


def lot(item_id, status):
    return SimpleNamespace(id=item_id, name=f"Лот {item_id}", price=299, status=status,
                           status_expiration_date=None, attachment=None, game=None, category=None)


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(showcase_module, "EXPIRED_SEEN_FILE", str(tmp_path / "seen.json"))
    fixer = make_fixer()
    notifier = RecordingNotifier()
    fixer.notifier = notifier
    mod = ShowcaseModule(fixer)
    holder: dict = {}

    def set_items(items, garbage=()):
        """garbage — лоты в чужих статусах, которые сервер кладёт в ответ под запрос EXPIRED
        (симуляция мусорного ответа 16.12.2026): фейк возвращает их НЕ фильтруя."""
        holder["items"] = items
        holder["garbage"] = list(garbage)

        def get_my_items(status, count, cursor):
            page = [it for it in holder["items"] if it.status in status] + holder["garbage"]
            return SimpleNamespace(items=page, page_info=None)
        fixer.account.get_my_items = get_my_items

    mod.set_items = set_items
    return mod, notifier, set_items, str(tmp_path / "seen.json")


def read_seen(path):
    with open(path, encoding="utf-8") as f:
        return set(json.load(f))


def test_foreign_statuses_are_not_notified(env):
    mod, notifier, set_items, seen_path = env
    # Первый проход: снять тихий снимок (один настоящий истёкший).
    set_items([lot("old", ItemStatuses.EXPIRED)])
    assert asyncio.run(mod.check_expired()) == []
    # Второй: сервер вернул под EXPIRED и активные, и проданные — защита не пускает.
    set_items([lot("old", ItemStatuses.EXPIRED), lot("new", ItemStatuses.EXPIRED)],
              garbage=[lot("act", ItemStatuses.APPROVED), lot("sold", ItemStatuses.SOLD)])
    fresh = asyncio.run(mod.check_expired())
    assert [it.id for it in fresh] == ["new"]
    assert notifier.expired == ["new"]
    # Чужие статусы — одна аномалия-предупреждение, без «снят».
    assert len(notifier.warnings) == 1
    assert "APPROVED" in notifier.warnings[0] and "SOLD" in notifier.warnings[0]
    # Чужие статусы не попали в seen-файл.
    assert read_seen(seen_path) == {"old", "new"}
    # Аномалия не спамится: тот же мусор в следующий проход — молчание.
    asyncio.run(mod.check_expired())
    assert len(notifier.warnings) == 1 and notifier.expired == ["new"]


def test_jump_requires_second_pass(env):
    mod, notifier, set_items, seen_path = env
    set_items([lot("a", ItemStatuses.EXPIRED), lot("b", ItemStatuses.EXPIRED)])
    assert asyncio.run(mod.check_expired()) == []
    # Резкий скачок: +5 снятых за раз — уведомлений нет, seen не тронут, есть предупреждение.
    ids = [f"x{i}" for i in range(5)]
    set_items([lot("a", ItemStatuses.EXPIRED), lot("b", ItemStatuses.EXPIRED)] +
              [lot(i, ItemStatuses.EXPIRED) for i in ids])
    fresh = asyncio.run(mod.check_expired())
    assert fresh == [] and notifier.expired == []
    assert read_seen(seen_path) == {"a", "b"}
    assert len(notifier.warnings) == 1
    # Второй проход с тем же набором — подтверждение: уведомления и файл обновились.
    fresh = asyncio.run(mod.check_expired())
    assert sorted(it.id for it in fresh) == sorted(ids)
    assert sorted(notifier.expired) == sorted(ids)
    assert read_seen(seen_path) == {"a", "b"} | set(ids)


def test_jump_vanished_means_garbage_response(env):
    mod, notifier, set_items, seen_path = env
    set_items([lot("a", ItemStatuses.EXPIRED)])
    assert asyncio.run(mod.check_expired()) == []
    # Скачок…, а в следующий проход набор вернулся к норме — мусорный ответ, не уведомляем.
    wave = [lot(f"y{i}", ItemStatuses.EXPIRED) for i in range(6)]
    set_items([lot("a", ItemStatuses.EXPIRED)] + wave)
    assert asyncio.run(mod.check_expired()) == [] and notifier.expired == []
    set_items([lot("a", ItemStatuses.EXPIRED)])
    fresh = asyncio.run(mod.check_expired())
    assert fresh == [] and notifier.expired == [] and len(notifier.warnings) == 1
    assert read_seen(seen_path) == {"a"}


def test_small_batch_notifies_immediately(env):
    mod, notifier, set_items, seen_path = env
    set_items([lot("a", ItemStatuses.EXPIRED)])
    assert asyncio.run(mod.check_expired()) == []
    set_items([lot("a", ItemStatuses.EXPIRED)] +
              [lot(f"n{i}", ItemStatuses.EXPIRED) for i in range(3)])
    fresh = asyncio.run(mod.check_expired())
    assert sorted(it.id for it in fresh) == ["n0", "n1", "n2"]
    assert sorted(notifier.expired) == ["n0", "n1", "n2"]
