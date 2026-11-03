"""Тесты конфигов Fixer (`fixer.settings`): загрузка, валидация, русские ошибки, сохранение."""
import pytest

from fixer.first_setup import check_token, normalize_cookies
from fixer.settings import (
    AutoDeliveryConfig,
    AutoDeliveryLot,
    AutoDeliveryStock,
    AutoResponseConfig,
    ConfigError,
    MainSettings,
    load_autodelivery_config,
    load_autoresponse_config,
    load_main_settings,
    save_autodelivery_config,
    save_autoresponse_config,
    save_main_settings,
)

VALID_MAIN = """
language = "ru"

[playerok]
cookies = "token=abc; __ddg5_=x"

[telegram]
token = "123:ABC"
admin_ids = [42]

[modules]
autoraise = true
"""


def test_load_main_settings_valid(tmp_path):
    path = tmp_path / "main.toml"
    path.write_text(VALID_MAIN, encoding="utf-8")
    settings = load_main_settings(str(path))
    assert settings.playerok.cookies.startswith("token=")
    assert settings.telegram.admin_ids == [42]
    assert settings.modules.autoraise is True
    assert settings.modules.autodelivery is True  # значение по умолчанию
    assert settings.notifications.new_deal is True


def test_load_main_settings_missing_file(tmp_path):
    with pytest.raises(ConfigError, match="не найден"):
        load_main_settings(str(tmp_path / "nope.toml"))


def test_load_main_settings_broken_toml(tmp_path):
    path = tmp_path / "main.toml"
    path.write_text("[playerok\ncookies=", encoding="utf-8")
    with pytest.raises(ConfigError, match="некорректный TOML"):
        load_main_settings(str(path))


def test_load_main_settings_missing_cookies_russian_error(tmp_path):
    path = tmp_path / "main.toml"
    path.write_text("[playerok]\nuser_agent = \"x\"\n", encoding="utf-8")
    with pytest.raises(ConfigError) as exc_info:
        load_main_settings(str(path))
    message = str(exc_info.value)
    assert "playerok.cookies" in message
    assert "обязательное поле отсутствует" in message


def test_cookies_without_token_rejected(tmp_path):
    path = tmp_path / "main.toml"
    path.write_text("[playerok]\ncookies = \"session=abc\"\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="token"):
        load_main_settings(str(path))


def test_unsupported_language_rejected():
    with pytest.raises(Exception, match="ru.*en|поддерживаются"):
        MainSettings.model_validate({"language": "de", "playerok": {"cookies": "token=x"}})


def test_main_settings_roundtrip(tmp_path):
    settings = MainSettings.model_validate({
        "playerok": {"cookies": "token=abc"},
        "telegram": {"token": "1:B", "admin_ids": [1, 2]},
    })
    path = tmp_path / "main.toml"
    save_main_settings(settings, str(path))
    loaded = load_main_settings(str(path))
    assert loaded.model_dump() == settings.model_dump()


def test_autoresponse_missing_file_is_empty(tmp_path):
    config = load_autoresponse_config(str(tmp_path / "nope.toml"))
    assert config.commands == {}


def test_autoresponse_roundtrip(tmp_path):
    config = AutoResponseConfig(commands={"!привет": "Привет, $username!"})
    path = tmp_path / "ar.toml"
    save_autoresponse_config(config, str(path))
    assert load_autoresponse_config(str(path)).commands == config.commands


def test_autoresponse_blank_response_rejected(tmp_path):
    path = tmp_path / "ar.toml"
    path.write_text("[commands]\n\"!x\" = \"  \"\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="пустой текст ответа"):
        load_autoresponse_config(str(path))


def test_autodelivery_roundtrip(tmp_path):
    config = AutoDeliveryConfig(
        stocks={"Склад с пробелами": AutoDeliveryStock(file="storage/stock/a.txt", deactivate_when_empty=True,
                                                         infinite=True)},
        lots={"1f1b8e6f-95a0": AutoDeliveryLot(stock="Склад с пробелами", name="⚡ Лот", item_id="1f1b8e6f-95a0",
                                              created_at="2026-09-25T13:42:39.061Z", image_id="img-1")},
    )
    path = tmp_path / "ad.toml"
    save_autodelivery_config(config, str(path))
    loaded = load_autodelivery_config(str(path))
    assert loaded == config


def test_old_format_is_moved_to_stocks(tmp_path):
    """Старый формат (у лота свой stock_file) переносится: склад с названием лота, лот к нему привязан.
    Прежний ключ автовосстановления не ломает запуск."""
    path = tmp_path / "ad.toml"
    path.write_text('[lots."Лот"]\nstock_file = "a.txt"\nrestore = true\ndeactivate_when_empty = true\n',
                    encoding="utf-8")
    config = load_autodelivery_config(str(path))
    assert config.stocks["Лот"].file == "a.txt" and config.stocks["Лот"].deactivate_when_empty is True
    assert config.lots["Лот"].stock == "Лот" and config.lots["Лот"].name == "Лот"
    from fixer.settings import ModulesSettings
    assert not hasattr(ModulesSettings(**{"autorestore": True}), "autorestore")


def test_lot_must_point_to_existing_stock(tmp_path):
    path = tmp_path / "ad.toml"
    path.write_text('[lots."id-1"]\nstock = "Нет такого"\n', encoding="utf-8")
    with pytest.raises(ConfigError, match="несуществующий склад"):
        load_autodelivery_config(str(path))


@pytest.mark.parametrize("raw,expected", [
    # Голое значение токена (JWT) — оборачивается в token=.
    ("eyJhbGciOiJIUzI1NiJ9.payload.signature", "token=eyJhbGciOiJIUzI1NiJ9.payload.signature"),
    ("  eyJhbGci.p.s  ", "token=eyJhbGci.p.s"),
    # Полная строка cookies — принимается как есть.
    ("token=eyJhbGci.p.s; __ddg5_=abc", "token=eyJhbGci.p.s; __ddg5_=abc"),
    ("  token=abc  ", "token=abc"),
    # Не похоже ни на что — None (мастер просит ещё раз).
    ("__ddg5_=abc; other=1", None),
    ("", None),
    ("   ", None),
])
def test_normalize_cookies(raw, expected):
    """Мастер настройки принимает и cookies, и голое значение токена (без 'token=')."""
    assert normalize_cookies(raw) == expected


def make_jwt(payload: dict) -> str:
    """Собирает фейковый JWT (подпись не проверяется — только структура и payload)."""
    import base64
    import json

    def encode(data: dict) -> str:
        return base64.urlsafe_b64encode(json.dumps(data).encode()).decode().rstrip("=")

    return f"{encode({'alg': 'HS256', 'typ': 'JWT'})}.{encode(payload)}.fakesignature"


def test_check_token_valid():
    import time
    token = make_jwt({"sub": "user-id", "exp": time.time() + 3600})
    assert check_token(f"token={token}; __ddg5_=x") is None


def test_check_token_without_exp_is_ok():
    assert check_token(f"token={make_jwt({'sub': 'user-id'})}") is None


def test_check_token_truncated():
    """Обрезанный при вставке токен (реальный кейс: Playerok отвечает на него HTTP 500)."""
    warning = check_token("token=eyJhbGciOiJIUzI1NiJ9.eyJzdWIi")
    assert warning is not None and "не целиком" in warning


def test_check_token_garbage_payload():
    warning = check_token("token=abc.@@@не-base64@@@.signature")
    assert warning is not None and "повреждён" in warning


def test_check_token_expired():
    warning = check_token(f"token={make_jwt({'exp': 1000})}")
    assert warning is not None and "просрочен" in warning


def test_digest_timezone_valid_and_empty():
    from fixer.settings import DigestSettings

    assert DigestSettings(timezone="Europe/Moscow").timezone == "Europe/Moscow"
    assert DigestSettings(timezone="").timezone is None
    assert DigestSettings().timezone is None


def test_digest_timezone_unknown_rejected():
    from pydantic import ValidationError

    from fixer.settings import DigestSettings

    with pytest.raises(ValidationError, match="часовой пояс"):
        DigestSettings(timezone="Mars/Olympus")


def test_offline_mode_is_not_a_setting(tmp_path):
    """--offline — свойство запуска: старый ключ offline_mode в main.toml игнорируется
    и пропадает при следующем сохранении (раньше тестовый --offline «прилипал»)."""
    path = tmp_path / "main.toml"
    path.write_text(VALID_MAIN.replace("[playerok]\n", "[playerok]\noffline_mode = true\n"),
                    encoding="utf-8")
    settings = load_main_settings(str(path))
    assert not hasattr(settings.playerok, "offline_mode")
    save_main_settings(settings, str(path))
    assert "offline_mode" not in path.read_text(encoding="utf-8")


def test_offline_flag_goes_to_runtime_not_settings(tmp_path, monkeypatch):
    """main() передаёт --offline в Fixer(offline=True) и ничего не пишет в настройки."""
    import fixer.core
    import fixer.main as main_mod

    path = tmp_path / "main.toml"
    path.write_text(VALID_MAIN, encoding="utf-8")
    monkeypatch.setattr(main_mod, "MAIN_CONFIG", str(path))
    created = {}

    class FakeFixer:
        restart_requested = False

        def __init__(self, settings, cli_proxy=None, offline=False):
            created["offline"] = offline
            created["settings"] = settings

        async def run(self):
            return None

    monkeypatch.setattr(fixer.core, "Fixer", FakeFixer)
    monkeypatch.setattr(main_mod, "setup_logging", lambda: None)
    assert main_mod.main(["--offline"]) == 0
    assert created["offline"] is True
    assert "offline_mode" not in path.read_text(encoding="utf-8")
