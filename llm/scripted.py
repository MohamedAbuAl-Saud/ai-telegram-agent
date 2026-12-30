from agent.models import LLMResponse, ToolCall


class ScriptedClient:
    def __init__(self, responses=None):
        self.responses = list(responses or [])
        self.calls = []

    def push(self, response):
        self.responses.append(response)

    def complete(self, messages, tools):
        self.calls.append({"messages": list(messages), "tools": list(tools)})
        if not self.responses:
            return LLMResponse(text="")
        item = self.responses.pop(0)
        if callable(item):
            item = item(messages, tools)
        return item


def _last_tool_output(messages):
    for message in reversed(messages):
        if message.role == "tool":
            return message.content
    return ""


def clock_script():
    def answer(messages, tools):
        stamp = _last_tool_output(messages)
        parts = stamp.split()
        clock = parts[1][:5] if len(parts) > 1 else stamp
        zone = parts[2] if len(parts) > 2 else ""
        return LLMResponse(text=f"دلوقتي الساعة {clock} بتوقيت {zone}.")

    return [
        LLMResponse(tool_calls=[ToolCall(name="current_time", arguments={}, call_id="call_1")]),
        answer,
    ]
