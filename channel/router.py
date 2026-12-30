import logging
import time

logger = logging.getLogger(__name__)

HELP_TEXT = """I am a personal assistant running on Telegram.

/start - getting started
/usage - today's usage and your plan
/facts - what I remember about you
/remember key=value - save a fact
/forget key - delete a fact
/plan - available plans"""


class Router:
    def __init__(self, agent, quota, client, memory, admin_ids=(), plans=None):
        self.agent = agent
        self.quota = quota
        self.client = client
        self.memory = memory
        self.admin_ids = tuple(int(item) for item in admin_ids)
        self.plans = plans or {}

    def is_admin(self, user_id):
        return bool(self.admin_ids) and int(user_id) in self.admin_ids

    def is_allowed(self, user_id):
        if not self.admin_ids:
            return True
        return int(user_id) in self.admin_ids

    def _send(self, chat_id, text, reply_to=None):
        return self.client.send_message(chat_id, text, reply_to=reply_to)

    def handle_command(self, user_id, chat_id, text, reply_to):
        command, _, argument = text.partition(" ")
        command = command.split("@")[0].lower()
        argument = argument.strip()
        if command == "/start":
            self._send(chat_id, HELP_TEXT, reply_to=reply_to)
            return True
        if command == "/usage":
            status = self.quota.status(user_id)
            self._send(chat_id, status.summary(), reply_to=reply_to)
            return True
        if command == "/plan":
            lines = ["Available plans:"]
            for name, entry in self.plans.items():
                lines.append(f"- {name}: {entry['daily_minutes']} min per day ({entry['price']})")
            self._send(chat_id, "\n".join(lines), reply_to=reply_to)
            return True
        if command == "/facts":
            facts = self.memory.facts(user_id)
            if not facts:
                self._send(chat_id, "Nothing saved about you yet.", reply_to=reply_to)
            else:
                body = "\n".join(f"- {key}: {value}" for key, value in sorted(facts.items()))
                self._send(chat_id, body, reply_to=reply_to)
            return True
        if command == "/remember":
            key, _, value = argument.partition("=")
            if not key.strip() or not value.strip():
                self._send(chat_id, "Format: /remember key=value", reply_to=reply_to)
                return True
            self.memory.remember(user_id, key.strip(), value.strip())
            self._send(chat_id, f"Saved: {key.strip()}", reply_to=reply_to)
            return True
        if command == "/forget":
            if not argument:
                self._send(chat_id, "Format: /forget key", reply_to=reply_to)
                return True
            self.memory.forget(user_id, argument)
            self._send(chat_id, f"Deleted: {argument}", reply_to=reply_to)
            return True
        return False

    def handle_update(self, update):
        message = update.get("message") or {}
        chat = message.get("chat") or {}
        author = message.get("from") or {}
        chat_id = chat.get("id")
        user_id = author.get("id")
        text = (message.get("text") or "").strip()
        message_id = message.get("message_id")
        if chat_id is None or user_id is None or not text:
            return None
        if not self.is_allowed(user_id):
            logger.info("rejected user %s", user_id)
            self._send(chat_id, "This account is not enabled. Contact the bot owner.", reply_to=message_id)
            return None
        if text.startswith("/"):
            if self.handle_command(user_id, chat_id, text, message_id):
                return None
        status = self.quota.status(user_id)
        if not status.allowed:
            self._send(
                chat_id,
                f"Your time for today is used up ({status.plan}). It resets at midnight.",
                reply_to=message_id,
            )
            return None
        started = time.monotonic()
        try:
            turn = self.agent.run(user_id, text)
        except Exception as exc:
            logger.exception("agent turn failed for %s", user_id)
            self._send(chat_id, f"Something went wrong while answering: {type(exc).__name__}", reply_to=message_id)
            return None
        elapsed = max(1, int(round(time.monotonic() - started)))
        self.quota.consume(user_id, elapsed)
        self._send(chat_id, turn.reply, reply_to=message_id)
        return turn.reply
