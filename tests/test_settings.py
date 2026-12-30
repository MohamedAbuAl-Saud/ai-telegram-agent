import os

from config.settings import load_dotenv, load_settings


def test_dotenv_sets_missing_values(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text('TELEGRAM_BOT_TOKEN="abc:123"\nADMIN_USER_IDS=10, 20\n# ignored\n', encoding="utf-8")
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    load_dotenv(env_file)
    assert os.environ["TELEGRAM_BOT_TOKEN"] == "abc:123"


def test_dotenv_does_not_override(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("GEMINI_MODEL=from-file\n", encoding="utf-8")
    monkeypatch.setenv("GEMINI_MODEL", "from-env")
    load_dotenv(env_file)
    assert os.environ["GEMINI_MODEL"] == "from-env"


def test_load_settings_parses_lists_and_bools(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "TELEGRAM_BOT_TOKEN=tok\nADMIN_USER_IDS=1,2,3\nBROWSER_ENABLED=true\nFREE_DAILY_MINUTES=45\n",
        encoding="utf-8",
    )
    for key in ("TELEGRAM_BOT_TOKEN", "ADMIN_USER_IDS", "BROWSER_ENABLED", "FREE_DAILY_MINUTES"):
        monkeypatch.delenv(key, raising=False)
    settings = load_settings(str(env_file))
    assert settings.telegram_token == "tok"
    assert settings.admin_user_ids == (1, 2, 3)
    assert settings.browser_enabled is True
    assert settings.free_daily_minutes == 45


def test_missing_requirements_lists_what_is_absent(settings):
    from dataclasses import replace

    broken = replace(settings, telegram_token="", gemini_api_key="", llm_provider="gemini")
    assert broken.missing_requirements() == ["TELEGRAM_BOT_TOKEN", "GEMINI_API_KEY"]
    assert settings.missing_requirements() == []
