import json
import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import load_settings
from llm.scripted import ScriptedClient, clock_script
from run import build_app
from scripts.mock_telegram import MockTelegramServer, build_update


def main():
    updates = [
        build_update("/start", update_id=1, message_id=1),
        build_update("كام الساعة دلوقتي؟", update_id=2, message_id=2),
        build_update("/usage", update_id=3, message_id=3),
    ]
    server = MockTelegramServer(updates=updates, port=0).start()
    settings = replace(
        load_settings(),
        telegram_api_base=server.api_base,
        telegram_token="123456:TEST-TOKEN-NOT-REAL",
        database_path="data/e2e.db",
        llm_provider="scripted",
    )
    app = build_app(settings, llm=ScriptedClient(clock_script()))
    try:
        from run import run_polling

        print("mock telegram api :", server.api_base)
        print("bot token        : 123456:TEST-TOKEN-NOT-REAL (fake)")
        print("updates queued   :", len(updates))
        code = run_polling(app, once=True)
        print("-" * 68)
        for index, payload in enumerate(server.sent, start=1):
            text = (payload.get("text") or "").replace("\n", " | ")
            print(f"sendMessage {index} -> chat {payload.get('chat_id')}: {text}")
        methods = [call["method"] for call in server.calls]
        print("-" * 68)
        print("api calls        :", json.dumps(methods))
        print("exit code        :", code)
    finally:
        app.close()
        server.stop()


if __name__ == "__main__":
    main()
