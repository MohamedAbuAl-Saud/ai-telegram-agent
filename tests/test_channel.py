import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from channel.client import TelegramClient, TelegramError
from channel.formatting import escape_markdown_v2, split_text
from scripts.mock_telegram import MockTelegramServer, build_update


def test_split_text_keeps_short_text_whole():
    assert split_text("hello", 100) == ["hello"]


def test_split_text_breaks_long_text_into_limits():
    text = "\n".join(f"line {index}" for index in range(200))
    chunks = split_text(text, 200)
    assert len(chunks) > 1
    assert all(len(chunk) <= 200 for chunk in chunks)
    assert "".join(chunks).replace("\n", "") == text.replace("\n", "")


def test_split_text_handles_single_huge_line():
    chunks = split_text("x" * 500, 120)
    assert len(chunks) == 5
    assert all(len(chunk) <= 120 for chunk in chunks)


def test_escape_markdown_v2_escapes_specials():
    assert escape_markdown_v2("a.b") == "a\\.b"


def test_client_sends_message_through_the_api():
    server = MockTelegramServer(port=0).start()
    try:
        client = TelegramClient("123:ABC", api_base=server.api_base, timeout=5)
        client.send_message(900, "hello there")
        assert server.sent[0]["chat_id"] == 900
        assert server.sent[0]["text"] == "hello there"
    finally:
        server.stop()


def test_client_splits_long_messages():
    server = MockTelegramServer(port=0).start()
    try:
        client = TelegramClient("123:ABC", api_base=server.api_base, timeout=5, max_chars=50)
        client.send_message(900, "word " * 60)
        assert len(server.sent) > 1
    finally:
        server.stop()


def test_client_returns_updates():
    update = build_update("hi", update_id=42)
    server = MockTelegramServer(updates=[update], port=0).start()
    try:
        client = TelegramClient("123:ABC", api_base=server.api_base, timeout=5)
        updates = client.get_updates(offset=42)
        assert updates[0]["update_id"] == 42
    finally:
        server.stop()


def test_client_requires_a_token():
    with pytest.raises(TelegramError):
        TelegramClient("")


def test_client_raises_on_api_error():
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.dumps({"ok": False, "description": "Unauthorized"}).encode()
            self.send_response(401)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        client = TelegramClient("123:ABC", api_base=f"http://127.0.0.1:{server.server_address[1]}", timeout=5)
        with pytest.raises(TelegramError) as error:
            client.get_me()
        assert "Unauthorized" in str(error.value)
    finally:
        server.shutdown()
        server.server_close()
