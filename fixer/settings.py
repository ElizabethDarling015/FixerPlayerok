"""
Настройки Fixer: pydantic-модели + TOML-файлы в папке `configs/`.

Три файла конфигурации:

- `configs/main.toml` — главный: cookies Playerok, Telegram-бот, переключатели модулей, интервалы.
- `configs/autoresponse.toml` — команды автоответчика (`[commands]`: команда = текст ответа).
- `configs/autodelivery.toml` — автовыдача: склады (`[stocks."Название"]`) и лоты, привязанные к ним
  (`[lots."<ID лота>"]`).
- `configs/blacklist.toml` — чёрный список покупателей (`usernames = [...]`).

Ошибки валидации переводятся в человекочитаемый русский текст (`format_validation_error`).
"""
from __future__ import annotations

import os
import tomllib
from typing import TypeVar

from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict, TomlConfigSettingsSource

from .toml_utils import write_toml

#: Папки по умолчанию (относительно рабочей директории запуска).
CONFIG_DIR = "configs"
STORAGE_DIR = "storage"

MAIN_CONFIG = os.path.join(CONFIG_DIR, "main.toml")
AUTORESPONSE_CONFIG = os.path.join(CONFIG_DIR, "autoresponse.toml")
AUTODELIVERY_CONFIG = os.path.join(CONFIG_DIR, "autodelivery.toml")
BLACKLIST_CONFIG = os.path.join(CONFIG_DIR, "blacklist.toml")


# ----------------------------------------------------------------------
# Модели main.toml
# ----------------------------------------------------------------------

class PlayerokSettings(BaseModel):
    """Секция `[playerok]` — доступ к аккаунту Playerok."""

    cookies: str = Field(min_length=1)
    user_agent: str | None = None
    proxy: str | None = None
    #: Пауза между циклами опроса Runner, с (оплаты и сообщения приходят сразу через WebSocket,
    #: опрос — страховка и подтверждения/споры/возвраты).
    requests_delay: float = Field(default=15.0, gt=0)
    requests_timeout: float = Field(default=30.0, gt=0)


    @field_validator("cookies")
    @classmethod
    def _cookies_must_contain_token(cls, value: str) -> str:
        if "token=" not in value:
            raise ValueError("в cookies не найден 'token=' — скопируйте cookies авторизованного аккаунта")
        return value


class TelegramSettings(BaseModel):
    """Секция `[telegram]` — управляющий Telegram-бот."""

    token: str = ""
    admin_ids: list[int] = Field(default_factory=list)


class ModulesSettings(BaseModel):
    """Секция `[modules]` — переключатели модулей Fixer.

    Старые ключи `autoresponse` и `autorestore` (и секция `[online]`) в main.toml просто
    игнорируются: шаблоны автоответчика (`!!команда`) работают всегда, автовосстановление удалено.

    `online` — «Вечный онлайн»: Runner каждый цикл опроса запрашивает профиль, а этот запрос
    держит аккаунт «в сети». Выключен — бот не запрашивает профиль и баланс в фоне: сообщения,
    сделки и ответы покупателям статус «в сети» не ставят, после старта он гаснет за ~1 минуту."""

    autodelivery: bool = True
    autoraise: bool = False
    online: bool = True
    digest: bool = True
    night: bool = False


class RaiseParams(BaseModel):
    """Параметры автоподнятия — один и тот же набор для общих настроек и для каждого лота.

    Режимы: ``position`` — лот поднимается, когда выпал ниже места `position` (проверка раз
    в `check_interval` с, нужно `streak` проверок подряд, не чаще раза в `cooldown` с);
    ``interval`` — лот поднимается раз в `interval` с. Ночью (если включено) действуют свои
    место / интервал / лимит. Лимит трат — на «день» и на «ночь» отдельно (без ночного
    режима — на календарные сутки), 0 — без лимита. Время — пояс продавца.
    """

    mode: str = "position"
    position: int = Field(default=10, ge=1, le=500)
    interval: float = Field(default=60 * 60, gt=0)
    check_interval: int = Field(default=240, ge=30, le=24 * 3600)
    cooldown: int = Field(default=600, ge=0, le=7 * 24 * 3600)
    streak: int = Field(default=2, ge=1, le=5)
    day_limit: int = Field(default=0, ge=0)
    min_balance_reserve: int = Field(default=0, ge=0)
    night_enabled: bool = False
    night_from: str = "23:00"
    night_to: str = "08:00"
    night_position: int = Field(default=25, ge=1, le=500)
    night_interval: float = Field(default=4 * 60 * 60, gt=0)
    night_limit: int = Field(default=0, ge=0)

    @field_validator("mode")
    @classmethod
    def _mode_known(cls, value: str) -> str:
        if value not in ("position", "interval"):
            raise ValueError("режим автоподнятия — 'position' или 'interval'")
        return value

    @field_validator("night_from", "night_to")
    @classmethod
    def _night_time(cls, value: str) -> str:
        return _check_hhmm(value)


class LotRaiseSettings(RaiseParams):
    """Секция `[autoraise.lots."<ID лота>"]` — собственные настройки автоподнятия лота.

    Полный набор параметров, независимый от общих: при первой настройке лота он копируется
    из общих настроек, дальше лот настраивается отдельно (кнопка «Автоподнятие» в карточке
    товара). Общие настройки продолжают действовать для отмеченных лотов без своих настроек,
    а общий лимит трат и общий неснижаемый остаток — потолок для всех лотов сразу."""


class AutoRaiseSettings(RaiseParams):
    """Секция `[autoraise]` — автоподнятие отмеченных премиум-лотов (см. `fixer/autoraise.py`).

    Параметры секции — общие настройки: они действуют для отмеченных лотов, у которых нет
    своих (`lots`), и служат образцом для первой настройки лота. Подробности о режимах — в
    `RaiseParams`.
    """

    #: ID отмеченных лотов (поднимаются только они).
    items: list[str] = Field(default_factory=list)
    #: Собственные настройки лотов (ключ — ID лота). Отметка лота (`items`) от них не зависит.
    lots: dict[str, LotRaiseSettings] = Field(default_factory=dict)

    def for_lot(self, item_id: str) -> RaiseParams:
        """Настройки, по которым работает лот: собственные, а если их нет — общие."""
        lot = self.lots.get(item_id)
        return lot if lot is not None else self

    def ensure_lot(self, item_id: str) -> LotRaiseSettings:
        """Собственные настройки лота; если их ещё нет — копия общих на этот момент."""
        lot = self.lots.get(item_id)
        if lot is None:
            lot = LotRaiseSettings.model_validate(self.model_dump(exclude={"items", "lots"}))
            self.lots[item_id] = lot
        return lot

    def drop_lot(self, item_id: str) -> None:
        """Удаляет собственные настройки лота — он снова работает по общим."""
        self.lots.pop(item_id, None)


class AutoDeliverySettings(BaseModel):
    """Секция `[autodelivery]` — общие параметры авто-выдачи (лоты — в autodelivery.toml)."""

    delivery_text: str = "Спасибо за покупку! Вот ваш товар:\n{item}"
    ledger_file: str = os.path.join(STORAGE_DIR, "autodelivery_ledger.sqlite3")


class DigestSettings(BaseModel):
    """Секция `[digest]` — ежедневная сводка в Telegram."""

    time: str = "21:00"
    #: Часовой пояс продавца (IANA, например "Europe/Moscow"). Пустое значение —
    #: локальный пояс сервера; на UTC-сервере «день продаж» будет смещён.
    timezone: str | None = None

    @field_validator("time")
    @classmethod
    def _time_format(cls, value: str) -> str:
        parts = value.strip().split(":")
        if len(parts) != 2 or not all(part.isdigit() for part in parts) \
                or not (0 <= int(parts[0]) <= 23 and 0 <= int(parts[1]) <= 59):
            raise ValueError("время сводки должно быть в формате ЧЧ:ММ, например '21:00'")
        return f"{int(parts[0]):02d}:{int(parts[1]):02d}"

    @field_validator("timezone")
    @classmethod
    def _timezone_must_exist(cls, value: str | None) -> str | None:
        if not value:
            return None
        try:
            from zoneinfo import ZoneInfo
            ZoneInfo(value)
        except Exception:
            raise ValueError(f"неизвестный часовой пояс {value!r} — используйте имя IANA, например 'Europe/Moscow'")
        return value


def _check_hhmm(value: str) -> str:
    parts = value.strip().split(":")
    if len(parts) != 2 or not all(part.isdigit() for part in parts) \
            or not (0 <= int(parts[0]) <= 23 and 0 <= int(parts[1]) <= 59):
        raise ValueError("время должно быть в формате ЧЧ:ММ, например '22:00'")
    return f"{int(parts[0]):02d}:{int(parts[1]):02d}"


DEFAULT_NIGHT_TEXT = (
    "🌙 Спасибо за покупку, $username!\n"
    "Сейчас у меня ночь: товар выдаётся автоматически, а на вопросы отвечу утром, после 09:00."
)


DEFAULT_NIGHT_REPLY_TEXT = (
    "🌙 $username, сейчас у меня ночь — я сплю.\n"
    "Ваше сообщение не потеряется: отвечу утром, после 09:00."
)


class NightSettings(BaseModel):
    """Секция `[night]` — ночные сообщения покупателю.

    * `text` — после оплаты лота ночью (в чат сделки, один раз на сделку);
    * `reply_text` — ответ, когда покупатель пишет ночью (по любой сделке), не чаще раза в час
      на один чат.

    Окно — по часовому поясу продавца (`[digest] timezone`); может переходить через полночь
    (22:00 → 09:00). В текстах можно использовать $username, в `text` — ещё $item."""

    start: str = "22:00"
    end: str = "09:00"
    text: str = DEFAULT_NIGHT_TEXT
    reply_text: str = DEFAULT_NIGHT_REPLY_TEXT

    @field_validator("start", "end")
    @classmethod
    def _time_format(cls, value: str) -> str:
        return _check_hhmm(value)


class NotificationsSettings(BaseModel):
    """Секция `[notifications]` — какие уведомления слать в Telegram."""

    # «Новая сделка» и «Оплата лота» — одно уведомление (сделка без оплаты не возникает),
    # поэтому один тумблер. Старый ключ item_paid в main.toml игнорируется.
    new_deal: bool = True
    delivery: bool = True
    new_message: bool = False
    new_review: bool = True
    deal_problem: bool = True
    deal_confirmed: bool = True
    deal_rolled_back: bool = True
    item_raised: bool = True
    insufficient_balance: bool = True
    errors: bool = True
    stock_empty: bool = True
    item_expired: bool = True
    #: Напоминание бота за сутки до снятия лота по сроку выставления.
    item_expiring: bool = True
    blacklist: bool = True


class MainSettings(BaseSettings):
    """Главный конфиг Fixer (`configs/main.toml`)."""

    model_config = SettingsConfigDict(toml_file=MAIN_CONFIG, extra="ignore")

    language: str = "ru"
    playerok: PlayerokSettings
    telegram: TelegramSettings = TelegramSettings()
    modules: ModulesSettings = ModulesSettings()
    autoraise: AutoRaiseSettings = AutoRaiseSettings()
    autodelivery: AutoDeliverySettings = AutoDeliverySettings()
    digest: DigestSettings = DigestSettings()
    night: NightSettings = NightSettings()
    notifications: NotificationsSettings = NotificationsSettings()

    @field_validator("language")
    @classmethod
    def _language_supported(cls, value: str) -> str:
        if value not in ("ru", "en"):
            raise ValueError("поддерживаются языки 'ru' и 'en'")
        return value

    @classmethod
    def settings_customise_sources(cls, settings_cls, init_settings: PydanticBaseSettingsSource,
                                   env_settings: PydanticBaseSettingsSource,
                                   dotenv_settings: PydanticBaseSettingsSource,
                                   file_secret_settings: PydanticBaseSettingsSource):
        # Приоритет: аргументы конструктора (тесты) > TOML-файл. env/.env не используем — решение
        # пользователя: конфигурация только файлами/кодом.
        return (init_settings, TomlConfigSettingsSource(settings_cls))


# ----------------------------------------------------------------------
# Модели autoresponse.toml / autodelivery.toml
# ----------------------------------------------------------------------

class AutoResponseConfig(BaseModel):
    """Конфиг автоответчика: `[commands]` — таблица `команда = текст ответа`."""

    commands: dict[str, str] = Field(default_factory=dict)

    @field_validator("commands")
    @classmethod
    def _commands_not_blank(cls, value: dict[str, str]) -> dict[str, str]:
        for command, response in value.items():
            if not command.strip():
                raise ValueError("пустая команда недопустима")
            if not response.strip():
                raise ValueError(f"у команды {command!r} пустой текст ответа")
        return value


class AutoDeliveryStock(BaseModel):
    """Склад автовыдачи (`[stocks."Название"]` в autodelivery.toml): файл с позициями товара.

    К одному складу можно привязать несколько лотов (например, разные креативы одного товара):
    каждая продажа с любого из них забирает следующую позицию.
    """

    file: str = Field(min_length=1)
    #: Бесконечный склад: одна позиция выдаётся каждому покупателю и не убывает.
    infinite: bool = False
    #: Снять с продажи лоты этого склада, когда он опустел (иначе с «Оставлять в продаже»
    #: их продолжат покупать без товара).
    deactivate_when_empty: bool = False


class AutoDeliveryLot(BaseModel):
    """Лот, привязанный к складу (`[lots."<ID лота>"]` в autodelivery.toml).

    Проданная копия лота у Playerok получает новый ID, но сохраняет дату создания и картинку
    исходного лота — по ним бот и узнаёт, с какого лота продажа (название можно менять).
    """

    stock: str = Field(min_length=1)
    #: Название лота (последнее известное) — для экранов и запасного сравнения.
    name: str = ""
    #: ID лота на витрине. Пусто у записей старого формата (привязка только по названию) —
    #: бот дополнит их сам, когда увидит лот на витрине.
    item_id: str = ""
    #: Дата создания лота (ISO-строка Playerok).
    created_at: str = ""
    #: ID картинки лота.
    image_id: str = ""
    #: Дополнительные склады лота: с них товар выдаётся только вручную — кнопкой
    #: «📦 Выдать доп.» под «Новой сделкой» и в карточке «⏳ Сделок в работе».
    #: Автовыдача всегда идёт с основного склада (`stock`), даже если он пуст.
    extra_stocks: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _extras_without_main(self):
        """Без основного склада и повторов (порядок добавления сохраняется)."""
        seen: list[str] = []
        for name in self.extra_stocks:
            if name and name != self.stock and name not in seen:
                seen.append(name)
        self.extra_stocks = seen
        return self


class AutoDeliveryConfig(BaseModel):
    """Конфиг автовыдачи: склады и лоты, привязанные к ним.

    Ключ в `lots` — ID лота на витрине, у записей старого формата — его название.
    """

    stocks: dict[str, AutoDeliveryStock] = Field(default_factory=dict)
    lots: dict[str, AutoDeliveryLot] = Field(default_factory=dict)

    @model_validator(mode="before")
    @classmethod
    def _migrate_legacy(cls, data):
        """Старый формат: `[lots."Название"] stock_file = …` — у каждого лота свой склад."""
        if not isinstance(data, dict):
            return data
        lots = data.get("lots")
        if not isinstance(lots, dict) or not any(
                isinstance(lot, dict) and "stock_file" in lot for lot in lots.values()):
            return data
        stocks = dict(data.get("stocks") or {})
        new_lots = {}
        for name, lot in lots.items():
            if not isinstance(lot, dict) or "stock_file" not in lot:
                new_lots[name] = lot
                continue
            stock_name = name
            stocks.setdefault(stock_name, {
                "file": lot["stock_file"],
                "deactivate_when_empty": bool(lot.get("deactivate_when_empty", False)),
            })
            new_lots[name] = {"stock": stock_name, "name": name}
        return {**data, "stocks": stocks, "lots": new_lots}

    @model_validator(mode="after")
    def _lots_point_to_stocks(self):
        for key, lot in self.lots.items():
            if lot.stock not in self.stocks:
                raise ValueError(f"лот {lot.name or key!r} ссылается на несуществующий склад {lot.stock!r}")
            # Пропавший доп. склад (удалён руками из toml) — просто не показываем.
            lot.extra_stocks = [name for name in lot.extra_stocks if name in self.stocks]
        return self

    def lots_of(self, stock: str) -> list[tuple[str, AutoDeliveryLot]]:
        """Лоты, для которых склад основной: [(ключ, лот)] по названию."""
        found = [(key, lot) for key, lot in self.lots.items() if lot.stock == stock]
        return sorted(found, key=lambda pair: (pair[1].name or pair[0]).lower())

    def extra_lots_of(self, stock: str) -> list[tuple[str, AutoDeliveryLot]]:
        """Лоты, для которых склад дополнительный: [(ключ, лот)] по названию."""
        found = [(key, lot) for key, lot in self.lots.items() if stock in lot.extra_stocks]
        return sorted(found, key=lambda pair: (pair[1].name or pair[0]).lower())

    def remove_stock(self, stock: str) -> None:
        """Удаляет склад: лоты, где он основной, отвязываются целиком (вместе с их доп. складами —
        чтобы бот не начал сам выдавать с бывшего доп.), у остальных он убирается из доп."""
        for key, _ in self.lots_of(stock):
            del self.lots[key]
        for _, lot in self.extra_lots_of(stock):
            lot.extra_stocks = [name for name in lot.extra_stocks if name != stock]
        self.stocks.pop(stock, None)

    def lot_by_item_id(self, item_id: str | None) -> tuple[str, AutoDeliveryLot] | None:
        if not item_id:
            return None
        for key, lot in self.lots.items():
            if key == item_id or lot.item_id == item_id:
                return key, lot
        return None


class BlacklistConfig(BaseModel):
    """Чёрный список покупателей.

    `usernames` — ники Playerok (без учёта регистра), их добавляет продавец.
    `known_ids` — ник из списка → ID пользователя Playerok. Заполняется сам при первой сделке
    такого покупателя: дальше он узнаётся по ID, даже если сменит ник.
    """

    usernames: list[str] = Field(default_factory=list)
    known_ids: dict[str, str] = Field(default_factory=dict)

    @field_validator("usernames")
    @classmethod
    def _usernames_cleaned(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for username in value:
            username = username.strip()
            if username and username.casefold() not in (u.casefold() for u in cleaned):
                cleaned.append(username)
        return cleaned

    def _entry(self, username: str | None) -> str | None:
        if not username:
            return None
        needle = username.strip().casefold()
        return next((u for u in self.usernames if u.casefold() == needle), None)

    def contains(self, username: str | None, user_id: str | None = None) -> bool:
        """Покупатель в чёрном списке: по нику (без учёта регистра) или по запомненному ID."""
        if self._entry(username) is not None:
            return True
        return bool(user_id) and user_id in {
            uid for name, uid in self.known_ids.items() if self._entry(name) is not None
        }

    def remember_id(self, username: str | None, user_id: str | None) -> bool:
        """Запоминает ID покупателя из списка. True — если что-то изменилось (нужно сохранить)."""
        entry = self._entry(username)
        if entry is None or not user_id or self.known_ids.get(entry) == user_id:
            return False
        self.known_ids[entry] = user_id
        return True

    def remove(self, username: str) -> None:
        """Убирает ник из списка вместе с запомненным ID."""
        self.usernames = [u for u in self.usernames if u != username]
        self.known_ids.pop(username, None)


# ----------------------------------------------------------------------
# Загрузка / сохранение / ошибки
# ----------------------------------------------------------------------

class ConfigError(Exception):
    """Ошибка чтения или валидации конфига (сообщение уже человекочитаемое, на русском)."""


def format_validation_error(error: ValidationError, path: str) -> str:
    """Переводит pydantic `ValidationError` в понятный русский текст со списком полей."""
    problems = []
    for issue in error.errors():
        location = ".".join(str(part) for part in issue["loc"]) or "<корень>"
        message = issue["msg"]
        # Самые частые английские сообщения pydantic переводим на русский.
        translations = {
            "Field required": "обязательное поле отсутствует",
            "Input should be a valid string": "ожидается строка",
            "Input should be a valid integer": "ожидается целое число",
            "Input should be a valid number": "ожидается число",
            "Input should be a valid boolean": "ожидается true или false",
            "Input should be a valid list": "ожидается список",
            "Input should be a valid dictionary": "ожидается таблица (секция TOML)",
        }
        for eng, rus in translations.items():
            if message.startswith(eng):
                message = rus
                break
        message = message.removeprefix("Value error, ")
        problems.append(f"  - {location}: {message}")
    return f"Ошибка в конфиге {path}:\n" + "\n".join(problems)


def _read_toml(path: str) -> dict:
    try:
        with open(path, "rb") as f:
            return tomllib.load(f)
    except FileNotFoundError:
        raise ConfigError(f"Файл конфигурации не найден: {path}")
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"Файл {path} — некорректный TOML: {exc}")


_ModelT = TypeVar("_ModelT", bound=BaseModel)


def _load_config(path: str, model_cls: type[_ModelT], *, missing_ok: bool) -> _ModelT:
    """
    Общая логика загрузки TOML-конфига: чтение → валидация pydantic → `ConfigError` по-русски.

    :param missing_ok: `True` — отсутствующий файл означает пустой конфиг (дефолты модели),
        `False` — отсутствие файла это ошибка (главный конфиг обязателен).
    """
    if missing_ok and not os.path.isfile(path):
        return model_cls()
    data = _read_toml(path)
    try:
        return model_cls.model_validate(data)
    except ValidationError as exc:
        raise ConfigError(format_validation_error(exc, path))


def _save_config(config: BaseModel, path: str, **dump_kwargs) -> None:
    """Общая логика сохранения конфига в TOML (с созданием папки)."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    write_toml(path, config.model_dump(**dump_kwargs))


def load_main_settings(path: str = MAIN_CONFIG) -> MainSettings:
    """Загружает и валидирует главный конфиг. Бросает `ConfigError` с русским описанием проблемы."""
    return _load_config(path, MainSettings, missing_ok=False)


def load_autoresponse_config(path: str = AUTORESPONSE_CONFIG) -> AutoResponseConfig:
    """Загружает конфиг автоответчика (отсутствующий файл — это пустой конфиг, не ошибка)."""
    return _load_config(path, AutoResponseConfig, missing_ok=True)


def load_autodelivery_config(path: str = AUTODELIVERY_CONFIG) -> AutoDeliveryConfig:
    """Загружает конфиг авто-выдачи (отсутствующий файл — это пустой конфиг, не ошибка)."""
    return _load_config(path, AutoDeliveryConfig, missing_ok=True)


def load_blacklist_config(path: str = BLACKLIST_CONFIG) -> BlacklistConfig:
    """Загружает чёрный список покупателей (отсутствующий файл — это пустой список, не ошибка)."""
    return _load_config(path, BlacklistConfig, missing_ok=True)


def save_main_settings(settings: MainSettings, path: str = MAIN_CONFIG) -> None:
    """Сохраняет главный конфиг обратно в TOML (используется ПУ при переключении настроек).

    Пишутся только значения, отличные от значений по умолчанию: иначе любое сохранение
    «замораживало» в файле все умолчания, и новые умолчания после обновления бота до вас
    не доходили (так в main.toml оставался прежний `requests_delay = 5`)."""
    _save_config(settings, path, exclude_none=True, exclude_defaults=True)


def save_autoresponse_config(config: AutoResponseConfig, path: str = AUTORESPONSE_CONFIG) -> None:
    """Сохраняет конфиг автоответчика в TOML."""
    _save_config(config, path)


def save_autodelivery_config(config: AutoDeliveryConfig, path: str = AUTODELIVERY_CONFIG) -> None:
    """Сохраняет конфиг авто-выдачи в TOML."""
    _save_config(config, path)


def save_blacklist_config(config: BlacklistConfig, path: str = BLACKLIST_CONFIG) -> None:
    """Сохраняет чёрный список покупателей в TOML."""
    _save_config(config, path)
