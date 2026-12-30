import pytest

from agent.memory import MemoryStore


def test_history_returns_chronological_tail(db):
    memory = MemoryStore(db)
    for index in range(5):
        memory.append(1, "user", f"message {index}")
    history = memory.history(1, limit=3)
    assert [item.content for item in history] == ["message 2", "message 3", "message 4"]


def test_history_is_isolated_per_user(db):
    memory = MemoryStore(db)
    memory.append(1, "user", "for one")
    memory.append(2, "user", "for two")
    assert [item.content for item in memory.history(1)] == ["for one"]
    assert [item.content for item in memory.history(2)] == ["for two"]


def test_facts_upsert_and_forget(db):
    memory = MemoryStore(db)
    memory.remember(1, "name", "Mohamed")
    memory.remember(1, "name", "Mohamed A.")
    assert memory.facts(1) == {"name": "Mohamed A."}
    memory.forget(1, "name")
    assert memory.facts(1) == {}


def test_remember_requires_key_and_value(db):
    memory = MemoryStore(db)
    with pytest.raises(ValueError):
        memory.remember(1, "", "value")
    with pytest.raises(ValueError):
        memory.remember(1, "key", "  ")


def test_clear_removes_messages_and_facts(db):
    memory = MemoryStore(db)
    memory.append(1, "user", "hi")
    memory.remember(1, "city", "Cairo")
    memory.clear(1)
    assert memory.message_count(1) == 0
    assert memory.facts(1) == {}
