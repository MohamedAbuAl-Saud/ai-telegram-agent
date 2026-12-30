import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class MockTelegramServer:
    def __init__(self, updates=None, host="127.0.0.1", port=8081):
        self.updates = list(updates or [])
        self.sent = []
        self.calls = []
        self.host = host
        self.port = port
        self._server = None
        self._thread = None

    @property
    def api_base(self):
        return f"http://{self.host}:{self._server.server_address[1]}"

    def _handle(self, method, payload):
        self.calls.append({"method": method, "payload": payload})
        if method == "getUpdates":
            offset = payload.get("offset")
            return [update for update in self.updates if offset is None or update["update_id"] >= offset]
        if method == "getMe":
            return {"id": 424242, "is_bot": True, "first_name": "Agent", "username": "agent_lab_bot"}
        if method == "sendMessage":
            self.sent.append(payload)
            return {
                "message_id": 1000 + len(self.sent),
                "chat": {"id": payload.get("chat_id")},
                "text": payload.get("text"),
            }
        return True

    def start(self):
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("content-length") or 0)
                raw = self.rfile.read(length) if length else b"{}"
                try:
                    payload = json.loads(raw or b"{}")
                except ValueError:
                    payload = {}
                method = self.path.rsplit("/", 1)[-1]
                body = json.dumps({"ok": True, "result": owner._handle(method, payload)}).encode("utf-8")
                self.send_response(200)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                return

        self._server = ThreadingHTTPServer((self.host, self.port), Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def stop(self):
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None


def build_update(text, user_id=555001, chat_id=555001, update_id=1, message_id=1):
    return {
        "update_id": update_id,
        "message": {
            "message_id": message_id,
            "date": 1767225600,
            "text": text,
            "chat": {"id": chat_id, "type": "private"},
            "from": {"id": user_id, "is_bot": False, "first_name": "Test"},
        },
    }


if __name__ == "__main__":
    server = MockTelegramServer(updates=[build_update("What time is it?")]).start()
    print(f"mock telegram listening on {server.api_base}")
    try:
        while True:
            threading.Event().wait(1)
    except KeyboardInterrupt:
        server.stop()
