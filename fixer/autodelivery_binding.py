"""С какого склада выдавать товар по сделке.

После продажи Playerok делает проданную копию лота с новым ID, и ссылки на исходный лот
в сделке нет. Но копия сохраняет **дату создания** исходного лота (до миллисекунд) и его
**картинку** (тот же ID файла) — это видно по сделкам в HAR. Поэтому привязка лота к складу
хранит ID лота, дату создания и ID картинки, а сделка узнаётся так:

1. по дате создания — если она есть и у сделки, и у привязки;
2. по картинке — если дата есть только с одной стороны;
3. по названию — только у привязок старого формата (без даты) или если в сделке нет ни даты,
   ни картинок. Название сравнивается без учёта регистра, лишних пробелов и невидимых
   символов эмодзи (U+FE0F и т. п.).

Если лот сделки похож на привязанный (то же название или та же картинка), но это другая
карточка, — это «двойник»: товар автоматически не выдаётся, бот присылает «⚠️ Товар не выдан»
с кнопкой «Выдать со склада» (вдруг это новая карточка, которую забыли привязать).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone

from .settings import AutoDeliveryConfig, AutoDeliveryLot

#: Невидимые символы, которыми отличаются «одинаковые» эмодзи (⚡ и ⚡️).
_INVISIBLE = dict.fromkeys(map(ord, "︎️​‌‍⁠﻿"))
_SPACES = re.compile(r"\s+")


def normalize_name(name: str | None) -> str:
    """Название для сравнения: без невидимых символов, регистра и лишних пробелов."""
    if not name:
        return ""
    text = unicodedata.normalize("NFC", name).translate(_INVISIBLE)
    return _SPACES.sub(" ", text).strip().casefold()


def normalize_created(value) -> str:
    """Дата создания для сравнения (до миллисекунд, UTC), пустая строка — неизвестна."""
    if not value:
        return ""
    if isinstance(value, datetime):
        moment = value
    else:
        text = str(value).strip()
        try:
            moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return text
    if moment.tzinfo is not None:
        moment = moment.astimezone(timezone.utc).replace(tzinfo=None)
    return moment.isoformat(timespec="milliseconds")


def item_images(item) -> set[str]:
    """ID картинок лота: у полного лота — `attachments`, у лота из списка — `attachment`."""
    ids: set[str] = set()
    for att in getattr(item, "attachments", None) or []:
        if getattr(att, "id", None):
            ids.add(att.id)
    att = getattr(item, "attachment", None)
    if getattr(att, "id", None):
        ids.add(att.id)
    return ids


def first_image(item) -> str:
    for att in getattr(item, "attachments", None) or []:
        if getattr(att, "id", None):
            return att.id
    att = getattr(item, "attachment", None)
    return getattr(att, "id", None) or ""


def has_fingerprint(item) -> bool:
    return bool(normalize_created(getattr(item, "created_at", None)) or item_images(item))


@dataclass
class Match:
    """Найденная привязка: ключ лота в конфиге, сам лот и его склад.

    `exact=False` — «двойник»: похоже на привязанный лот, но это другая карточка.
    """

    key: str
    lot: AutoDeliveryLot
    exact: bool = True

    @property
    def stock(self) -> str:
        return self.lot.stock


def match_item(config: AutoDeliveryConfig, item) -> Match | None:
    """Привязка для лота `item` (лот сделки или витрины) или `None`."""
    if item is None or not config.lots:
        return None
    created = normalize_created(getattr(item, "created_at", None))
    images = item_images(item)
    name = normalize_name(getattr(item, "name", None))
    lots = list(config.lots.items())

    if created:
        for key, lot in lots:
            if lot.created_at and normalize_created(lot.created_at) == created:
                return Match(key, lot)

    for key, lot in lots:
        if lot.image_id and lot.image_id in images and not (created and lot.created_at):
            return Match(key, lot)

    if name:
        bare_item = not created and not images
        for key, lot in lots:
            if normalize_name(lot.name or key) == name and (not lot.created_at or bare_item):
                return Match(key, lot)

    for key, lot in lots:
        same_image = bool(lot.image_id) and lot.image_id in images
        same_name = bool(name) and normalize_name(lot.name or key) == name
        if same_image or same_name:
            return Match(key, lot, exact=False)
    return None


def binding_from_item(item, stock: str) -> AutoDeliveryLot:
    """Новая привязка лота витрины к складу."""
    return AutoDeliveryLot(
        stock=stock,
        name=getattr(item, "name", None) or "",
        item_id=getattr(item, "id", None) or "",
        created_at=str(getattr(item, "created_at", None) or ""),
        image_id=first_image(item),
    )


def refresh_bindings(config: AutoDeliveryConfig, items) -> bool:
    """Сверяет привязки с лотами витрины. Возвращает `True`, если конфиг изменился.

    * у привязанного лота поменялись название или картинка — привязка обновляется;
    * привязка старого формата (только название) — получает ID, дату и картинку лота
      с таким названием и ключ — ID лота.
    """
    changed = False
    by_id = {getattr(item, "id", None): item for item in items if getattr(item, "id", None)}
    for key, lot in list(config.lots.items()):
        item_id = lot.item_id or (key if key in by_id else "")
        item = by_id.get(item_id) if item_id else None
        if item is None and not lot.item_id:
            wanted = normalize_name(lot.name or key)
            candidates = [it for it in items if normalize_name(getattr(it, "name", None)) == wanted
                          and config.lot_by_item_id(getattr(it, "id", None)) is None]
            if len(candidates) == 1:
                item = candidates[0]
        if item is None:
            continue
        name = getattr(item, "name", None) or lot.name
        image = first_image(item) or lot.image_id
        created = str(getattr(item, "created_at", None) or "") or lot.created_at
        if (lot.item_id, lot.name, lot.image_id, lot.created_at) != (item.id, name, image, created):
            lot.item_id, lot.name, lot.image_id, lot.created_at = item.id, name, image, created
            changed = True
        if key != item.id:
            del config.lots[key]
            config.lots[item.id] = lot
            changed = True
    return changed
