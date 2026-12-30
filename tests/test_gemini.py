from agent.errors import LLMError
from agent.models import LLMResponse, Message, ToolCall
from llm.gemini import GeminiClient


class FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload
        self.text = str(payload)

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, response):
        self.response = response
        self.requests = []

    def post(self, url, params=None, json=None, timeout=None):
        self.requests.append({"url": url, "params": params, "json": json, "timeout": timeout})
        return self.response


def build_client(response):
    session = FakeSession(response)
    client = GeminiClient("test-key", model="gemini-2.0-flash", session=session)
    return client, session


def test_payload_contains_system_instruction_and_tools():
    payload = {
        "candidates": [{"content": {"parts": [{"text": "hi"}]}}],
        "usageMetadata": {"totalTokenCount": 12},
    }
    client, session = build_client(FakeResponse(200, payload))
    messages = [
        Message(role="system", content="be brief"),
        Message(role="user", content="hello"),
        Message(role="assistant", content="", tool_calls=[ToolCall(name="clock", arguments={}, call_id="c1")]),
        Message(role="tool", content="12:00", tool_name="clock", tool_call_id="c1"),
    ]
    tools = [{"name": "clock", "description": "time", "parameters": {"type": "object", "properties": {}}}]
    result = client.complete(messages, tools)
    sent = session.requests[0]["json"]
    assert sent["systemInstruction"]["parts"][0]["text"] == "be brief"
    assert sent["tools"][0]["functionDeclarations"][0]["name"] == "clock"
    assert sent["contents"][1]["parts"][0]["functionCall"]["name"] == "clock"
    assert sent["contents"][2]["parts"][0]["functionResponse"]["response"]["result"] == "12:00"
    assert result.text == "hi"
    assert result.usage["totalTokenCount"] == 12


def test_function_call_is_parsed():
    payload = {
        "candidates": [
            {"content": {"parts": [{"functionCall": {"name": "clock", "args": {"timezone": "Africa/Cairo"}}}]}}
        ]
    }
    client, _ = build_client(FakeResponse(200, payload))
    result = client.complete([Message(role="user", content="time?")], [])
    assert isinstance(result, LLMResponse)
    assert result.tool_calls[0].name == "clock"
    assert result.tool_calls[0].arguments == {"timezone": "Africa/Cairo"}


def test_http_error_becomes_llm_error():
    client, _ = build_client(FakeResponse(403, {"error": "bad key"}))
    try:
        client.complete([Message(role="user", content="x")], [])
    except LLMError as error:
        assert "403" in str(error)
    else:
        raise AssertionError("expected LLMError")


def test_empty_candidates_becomes_llm_error():
    client, _ = build_client(FakeResponse(200, {"candidates": []}))
    try:
        client.complete([Message(role="user", content="x")], [])
    except LLMError as error:
        assert "no candidates" in str(error)
    else:
        raise AssertionError("expected LLMError")


def test_client_requires_api_key():
    try:
        GeminiClient("")
    except LLMError as error:
        assert "GEMINI_API_KEY" in str(error)
    else:
        raise AssertionError("expected LLMError")
