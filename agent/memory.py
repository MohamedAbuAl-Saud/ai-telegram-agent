from datetime import datetime, timezone

from agent.models import Message

MAX_FACT_LENGTH = 400


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class MemoryStore:
    def __init__(self, db):
        self.db = db

    def append(self, user_id, role, content, created_at=None):
        self.db.execute(
            "INSERT INTO messages (user_id, role, content, created_at) VALUES (?, ?, ?, ?)",
            (int(user_id), role, content, created_at or _now()),
        )

    def history(self, user_id, limit=12):
        rows = self.db.fetchall(
            "SELECT role, content FROM messages WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (int(user_id), int(limit)),
        )
        ordered = list(reversed(rows))
        return [Message(role=row["role"], content=row["content"]) for row in ordered]

    def remember(self, user_id, key, value):
        key = str(key).strip()[:80]
        value = str(value).strip()[:MAX_FACT_LENGTH]
        if not key or not value:
            raise ValueError("fact key and value are required")
        self.db.execute(
            "INSERT INTO facts (user_id, key, value, updated_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT (user_id, key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
            (int(user_id), key, value, _now()),
        )
        return key

    def forget(self, user_id, key):
        self.db.execute("DELETE FROM facts WHERE user_id = ? AND key = ?", (int(user_id), key))

    def facts(self, user_id):
        rows = self.db.fetchall("SELECT key, value FROM facts WHERE user_id = ? ORDER BY key", (int(user_id),))
        return {row["key"]: row["value"] for row in rows}

    def clear(self, user_id):
        self.db.execute("DELETE FROM messages WHERE user_id = ?", (int(user_id),))
        self.db.execute("DELETE FROM facts WHERE user_id = ?", (int(user_id),))

    def message_count(self, user_id):
        row = self.db.fetchone("SELECT COUNT(*) AS total FROM messages WHERE user_id = ?", (int(user_id),))
        return int(row["total"])
