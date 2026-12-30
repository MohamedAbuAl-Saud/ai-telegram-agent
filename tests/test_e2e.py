from dataclasses import replace

from llm.scripted import ScriptedClient, clock_script
from run import build_app, run_polling
from scripts.mock_telegram import MockTelegramServer, build_update


def test_full_pipeline_through_a_mock_telegram_api(settings, tmp_path):
    updates = [
        build_update("/start", update_id=1, message_id=1),
        build_update("كام الساعة؟", update_id=2, message_id=2),
        build_update("/usage", update_id=3, message_id=3),
    ]
    server = MockTelegramServer(updates=updates, port=0).start()
    try:
        live = replace(
            settings,
            telegram_api_base=server.api_base,
            database_path=str(tmp_path / "e2e.db"),
            workspace_dir=str(tmp_path / "files"),
        )
        app = build_app(live, llm=ScriptedClient(clock_script()))
        try:
            assert run_polling(app, once=True) == 0
        finally:
            app.close()
        texts = [payload["text"] for payload in server.sent]
        assert len(texts) == 3
        assert "/usage" in texts[0]
        assert "دلوقتي الساعة" in texts[1]
        assert "plan=free" in texts[2]
        methods = [call["method"] for call in server.calls]
        assert methods[0] == "getUpdates"
        assert methods.count("sendMessage") == 3
    finally:
        server.stop()
