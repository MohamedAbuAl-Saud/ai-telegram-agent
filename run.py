import argparse
import json
import logging
import sys
import tempfile
import time
from pathlib import Path
from dataclasses import dataclass, replace

from agent.core import AgentLoop
from agent.memory import MemoryStore
from channel.client import TelegramClient, TelegramError
from channel.router import Router
from config.settings import load_settings
from limits.quota import DEFAULT_PLANS, QuotaService
from llm.factory import build_llm
from storage.db import Database
from tools.defaults import build_registry

LOGGER = logging.getLogger("agent")


@dataclass
class App:
    settings: object
    db: Database
    memory: MemoryStore
    registry: object
    browser_session: object
    llm: object
    agent: AgentLoop
    quota: QuotaService
    client: TelegramClient
    router: Router

    def close(self):
        try:
            self.browser_session.close()
        finally:
            self.db.close()


def build_app(settings, llm=None):
    db = Database(settings.database_path)
    memory = MemoryStore(db)
    registry, browser_session = build_registry(settings)
    llm_client = llm or build_llm(settings)
    agent = AgentLoop(
        llm=llm_client,
        tools=registry,
        memory=memory,
        max_steps=settings.max_tool_steps,
        history_limit=settings.history_limit,
    )
    quota = QuotaService(db, free_daily_minutes=settings.free_daily_minutes, plans=DEFAULT_PLANS)
    client = TelegramClient(
        token=settings.telegram_token or "demo-token",
        api_base=settings.telegram_api_base,
        timeout=settings.request_timeout,
        max_chars=settings.max_reply_chars,
    )
    router = Router(
        agent=agent,
        quota=quota,
        client=client,
        memory=memory,
        admin_ids=settings.admin_user_ids,
        plans=quota.plans,
    )
    return App(settings, db, memory, registry, browser_session, llm_client, agent, quota, client, router)


def print_check(settings):
    report = {
        "telegram_api_base": settings.telegram_api_base,
        "telegram_token_set": settings.has_telegram_token,
        "llm_provider": settings.llm_provider,
        "llm_key_set": settings.has_llm_key,
        "database_path": settings.database_path,
        "workspace_dir": settings.workspace_dir,
        "admin_user_ids": list(settings.admin_user_ids),
        "free_daily_minutes": settings.free_daily_minutes,
        "max_tool_steps": settings.max_tool_steps,
        "browser_enabled": settings.browser_enabled,
        "search_key_set": bool(settings.search_api_key),
        "missing": settings.missing_requirements(),
    }
    print(json.dumps(report, indent=2))
    return 0 if not report["missing"] else 1


def run_polling(app, once=False):
    offset = None
    LOGGER.info("polling started against %s", app.settings.telegram_api_base)
    handled = 0
    while True:
        try:
            updates = app.client.get_updates(offset=offset, timeout=app.settings.poll_timeout)
        except TelegramError as exc:
            LOGGER.error("getUpdates failed: %s", exc)
            if once:
                return 1
            time.sleep(3)
            continue
        for update in updates:
            offset = update.get("update_id", 0) + 1
            app.router.handle_update(update)
            handled += 1
            LOGGER.info("handled update %s", update.get("update_id"))
        if once:
            LOGGER.info("single pass finished, handled=%s", handled)
            return 0


def run_demo(app):
    from scripts.demo import run_transcript

    run_transcript(app)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Telegram AI agent bot")
    parser.add_argument("--env", default=".env", help="path to the env file")
    parser.add_argument("--check", action="store_true", help="validate configuration and exit")
    parser.add_argument("--demo", action="store_true", help="run one offline turn with the scripted model")
    parser.add_argument("--once", action="store_true", help="single getUpdates pass, useful for smoke tests")
    parser.add_argument("--log-level", default=None)
    args = parser.parse_args(argv)

    settings = load_settings(args.env)
    logging.basicConfig(
        level=getattr(logging, (args.log_level or settings.log_level).upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    if args.check:
        return print_check(settings)

    llm = None
    if args.demo:
        from llm.scripted import ScriptedClient, clock_script

        demo_dir = tempfile.mkdtemp(prefix="agent-demo-")
        llm = ScriptedClient(clock_script())
        settings = replace(
            settings,
            llm_provider="scripted",
            database_path=str(Path(demo_dir) / "demo.db"),
            workspace_dir=str(Path(demo_dir) / "files"),
        )

    app = build_app(settings, llm=llm)
    try:
        if args.demo:
            return run_demo(app)
        missing = settings.missing_requirements()
        if missing:
            LOGGER.error("missing configuration: %s", ", ".join(missing))
            return 1
        return run_polling(app, once=args.once)
    except KeyboardInterrupt:
        LOGGER.info("stopped by user")
        return 0
    finally:
        app.close()


if __name__ == "__main__":
    sys.exit(main())
