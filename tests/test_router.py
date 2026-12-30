from agent.core import AgentLoop
from agent.memory import MemoryStore
from limits.quota import QuotaService
from llm.scripted import ScriptedClient
from channel.router import Router
from agent.models import LLMResponse
from tools.registry import ToolRegistry
from scripts.mock_telegram import build_update


class FakeClient:
    def __init__(self):
        self.sent = []

    def send_message(self, chat_id, text, reply_to=None, parse_mode=None):
        self.sent.append({"chat_id": chat_id, "text": text, "reply_to": reply_to})
        return [{"message_id": len(self.sent)}]


def build_router(db, responses=None, admin_ids=(), free_minutes=30):
    memory = MemoryStore(db)
    agent = AgentLoop(ScriptedClient(responses or [LLMResponse(text="hello there")]), ToolRegistry(), memory)
    quota = QuotaService(db, free_daily_minutes=free_minutes)
    client = FakeClient()
    return Router(agent, quota, client, memory, admin_ids=admin_ids, plans=quota.plans), client, memory, quota


def test_plain_message_gets_an_answer(db):
    router, client, memory, _ = build_router(db)
    router.handle_update(build_update("hi"))
    assert client.sent[0]["text"] == "hello there"
    assert memory.message_count(555001) == 2


def test_start_command_sends_help(db):
    router, client, _, _ = build_router(db)
    router.handle_update(build_update("/start"))
    assert "/usage" in client.sent[0]["text"]


def test_remember_and_facts_commands(db):
    router, client, memory, _ = build_router(db)
    router.handle_update(build_update("/remember city=Cairo"))
    router.handle_update(build_update("/facts"))
    assert memory.facts(555001) == {"city": "Cairo"}
    assert "Cairo" in client.sent[-1]["text"]


def test_non_admin_is_rejected_when_admins_are_set(db):
    router, client, memory, _ = build_router(db, admin_ids=(111,))
    router.handle_update(build_update("hello", user_id=999, chat_id=999))
    assert "not enabled" in client.sent[0]["text"]
    assert memory.message_count(999) == 0


def test_admin_is_allowed(db):
    router, client, _, _ = build_router(db, admin_ids=(555001,))
    router.handle_update(build_update("hello"))
    assert client.sent[0]["text"] == "hello there"


def test_quota_exhaustion_blocks_the_model(db):
    router, client, _, quota = build_router(db, free_minutes=30)
    quota.consume(555001, 1800)
    router.handle_update(build_update("hello again"))
    assert "used up" in client.sent[0]["text"]


def test_update_without_text_is_ignored(db):
    router, client, _, _ = build_router(db)
    assert router.handle_update({"update_id": 1, "message": {"chat": {"id": 1}, "from": {"id": 1}}}) is None
    assert client.sent == []


def test_agent_failure_is_reported_to_the_user(db):
    class BrokenLLM:
        def complete(self, messages, tools):
            raise RuntimeError("model down")

    memory = MemoryStore(db)
    agent = AgentLoop(BrokenLLM(), ToolRegistry(), memory)
    quota = QuotaService(db, free_daily_minutes=30)
    client = FakeClient()
    router = Router(agent, quota, client, memory)
    router.handle_update(build_update("hello"))
    assert "RuntimeError" in client.sent[0]["text"]
