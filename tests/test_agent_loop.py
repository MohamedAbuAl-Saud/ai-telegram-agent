import pytest

from agent.core import AgentLoop
from agent.models import LLMResponse, ToolCall
from agent.memory import MemoryStore
from llm.scripted import ScriptedClient
from tools.base import Tool
from tools.registry import ToolRegistry


def echo_tool():
    return Tool(
        name="echo",
        description="echo the text back",
        parameters={"type": "object", "properties": {"text": {"type": "string"}}},
        handler=lambda arguments: f"echo:{arguments.get('text', '')}",
    )


def build_loop(db, responses, max_steps=4):
    registry = ToolRegistry([echo_tool()])
    memory = MemoryStore(db)
    llm = ScriptedClient(responses)
    return AgentLoop(llm, registry, memory, max_steps=max_steps), memory, llm


def test_tool_call_then_final_answer(db):
    responses = [
        LLMResponse(tool_calls=[ToolCall(name="echo", arguments={"text": "hi"}, call_id="c1")]),
        LLMResponse(text="done"),
    ]
    loop, memory, llm = build_loop(db, responses)
    turn = loop.run(1, "say hi")
    assert turn.reply == "done"
    assert turn.steps == 2
    assert turn.stopped_reason == "final"
    assert turn.tool_results[0].content == "echo:hi"
    assert memory.message_count(1) == 2


def test_unknown_tool_returns_error_result(db):
    responses = [
        LLMResponse(tool_calls=[ToolCall(name="nope", arguments={}, call_id="c1")]),
        LLMResponse(text="tool missing"),
    ]
    loop, _, _ = build_loop(db, responses)
    turn = loop.run(1, "go")
    assert turn.tool_results[0].ok is False
    assert "unknown tool" in turn.tool_results[0].content


def test_max_steps_stops_the_loop(db):
    responses = [
        LLMResponse(tool_calls=[ToolCall(name="echo", arguments={"text": "1"}, call_id="c1")]),
        LLMResponse(tool_calls=[ToolCall(name="echo", arguments={"text": "2"}, call_id="c2")]),
        LLMResponse(tool_calls=[ToolCall(name="echo", arguments={"text": "3"}, call_id="c3")]),
    ]
    loop, _, llm = build_loop(db, responses, max_steps=2)
    turn = loop.run(1, "loop forever")
    assert turn.steps == 2
    assert turn.stopped_reason == "fallback"
    assert len(llm.calls) == 2


def test_history_is_sent_back_to_the_model(db):
    responses = [LLMResponse(text="first"), LLMResponse(text="second")]
    loop, _, llm = build_loop(db, responses)
    loop.run(1, "hello")
    loop.run(1, "again")
    second_call_messages = llm.calls[1]["messages"]
    roles = [message.role for message in second_call_messages]
    assert roles == ["system", "user", "assistant", "user"]
    assert second_call_messages[1].content == "hello"


def test_empty_message_is_rejected(db):
    loop, _, _ = build_loop(db, [])
    with pytest.raises(ValueError):
        loop.run(1, "   ")


def test_tool_schemas_are_exposed_to_the_model(db):
    loop, _, llm = build_loop(db, [LLMResponse(text="ok")])
    loop.run(1, "hi")
    assert llm.calls[0]["tools"][0]["name"] == "echo"
