import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config.settings import Settings
from storage.db import Database


@pytest.fixture
def db():
    database = Database(":memory:")
    yield database
    database.close()


@pytest.fixture
def settings(tmp_path):
    return Settings(
        telegram_token="123456:TEST-TOKEN-NOT-REAL",
        telegram_api_base="http://127.0.0.1:1",
        llm_provider="scripted",
        gemini_api_key="",
        gemini_model="gemini-2.0-flash",
        database_path=str(tmp_path / "agent.db"),
        workspace_dir=str(tmp_path / "files"),
        admin_user_ids=(),
        free_daily_minutes=30,
        max_tool_steps=4,
        history_limit=10,
        max_reply_chars=3900,
        request_timeout=10,
        poll_timeout=1,
        browser_enabled=False,
        search_api_key="",
        log_level="INFO",
    )
