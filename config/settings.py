import os
from dataclasses import dataclass
from pathlib import Path

TRUE_VALUES = {"1", "true", "yes", "on"}


def load_dotenv(path):
    file_path = Path(path)
    if not file_path.is_file():
        return
    for raw_line in file_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def env_str(name, default=""):
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip()


def env_int(name, default):
    value = env_str(name)
    if value == "":
        return default
    return int(value)


def env_bool(name, default=False):
    value = env_str(name).lower()
    if value == "":
        return default
    return value in TRUE_VALUES


def env_list(name):
    value = env_str(name)
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    telegram_token: str
    telegram_api_base: str
    llm_provider: str
    gemini_api_key: str
    gemini_model: str
    database_path: str
    workspace_dir: str
    admin_user_ids: tuple
    free_daily_minutes: int
    max_tool_steps: int
    history_limit: int
    max_reply_chars: int
    request_timeout: int
    poll_timeout: int
    browser_enabled: bool
    search_api_key: str
    log_level: str

    @property
    def has_telegram_token(self):
        return bool(self.telegram_token)

    @property
    def has_llm_key(self):
        return bool(self.gemini_api_key)

    def missing_requirements(self):
        missing = []
        if not self.telegram_token:
            missing.append("TELEGRAM_BOT_TOKEN")
        if self.llm_provider == "gemini" and not self.gemini_api_key:
            missing.append("GEMINI_API_KEY")
        return missing


def load_settings(env_file=".env"):
    load_dotenv(env_file)
    return Settings(
        telegram_token=env_str("TELEGRAM_BOT_TOKEN"),
        telegram_api_base=env_str("TELEGRAM_API_BASE", "https://api.telegram.org"),
        llm_provider=env_str("LLM_PROVIDER", "gemini").lower(),
        gemini_api_key=env_str("GEMINI_API_KEY"),
        gemini_model=env_str("GEMINI_MODEL", "gemini-2.0-flash"),
        database_path=env_str("DATABASE_PATH", "data/agent.db"),
        workspace_dir=env_str("WORKSPACE_DIR", "data/files"),
        admin_user_ids=tuple(int(item) for item in env_list("ADMIN_USER_IDS")),
        free_daily_minutes=env_int("FREE_DAILY_MINUTES", 30),
        max_tool_steps=env_int("MAX_TOOL_STEPS", 6),
        history_limit=env_int("HISTORY_LIMIT", 12),
        max_reply_chars=env_int("MAX_REPLY_CHARS", 3900),
        request_timeout=env_int("REQUEST_TIMEOUT", 45),
        poll_timeout=env_int("POLL_TIMEOUT", 25),
        browser_enabled=env_bool("BROWSER_ENABLED", False),
        search_api_key=env_str("SEARCH_API_KEY"),
        log_level=env_str("LOG_LEVEL", "INFO").upper(),
    )
