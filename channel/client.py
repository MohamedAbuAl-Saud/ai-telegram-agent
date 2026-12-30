import requests

from channel.formatting import split_text


class TelegramError(Exception):
    def __init__(self, message, status_code=None):
        super().__init__(message)
        self.status_code = status_code


class TelegramClient:
    def __init__(self, token, api_base="https://api.telegram.org", timeout=30, max_chars=3900, session=None):
        if not token:
            raise TelegramError("TELEGRAM_BOT_TOKEN is missing")
        self.token = token
        self.api_base = api_base.rstrip("/")
        self.timeout = timeout
        self.max_chars = max_chars
        self.session = session or requests.Session()

    @property
    def endpoint(self):
        return f"{self.api_base}/bot{self.token}"

    def call(self, method, payload=None):
        response = self.session.post(f"{self.endpoint}/{method}", json=payload or {}, timeout=self.timeout)
        try:
            data = response.json()
        except ValueError as exc:
            raise TelegramError(f"{method} returned non JSON body", response.status_code) from exc
        if not data.get("ok"):
            raise TelegramError(f"{method} failed: {data.get('description', 'unknown error')}", response.status_code)
        return data.get("result")

    def get_me(self):
        return self.call("getMe")

    def get_updates(self, offset=None, timeout=25):
        payload = {"timeout": timeout, "allowed_updates": ["message"]}
        if offset is not None:
            payload["offset"] = offset
        return self.call("getUpdates", payload)

    def send_message(self, chat_id, text, reply_to=None, parse_mode=None):
        sent = []
        for chunk in split_text(text, self.max_chars):
            payload = {"chat_id": chat_id, "text": chunk, "disable_web_page_preview": True}
            if reply_to:
                payload["reply_to_message_id"] = reply_to
            if parse_mode:
                payload["parse_mode"] = parse_mode
            sent.append(self.call("sendMessage", payload))
        return sent
