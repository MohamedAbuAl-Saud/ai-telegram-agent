import json

from agent.models import ToolResult
from tools.base import Tool

MAX_TOOL_OUTPUT = 6000


class ToolRegistry:
    def __init__(self, tools=None):
        self._tools = {}
        for tool in tools or []:
            self.register(tool)

    def register(self, tool):
        if not isinstance(tool, Tool):
            raise TypeError("registry accepts Tool instances only")
        self._tools[tool.name] = tool
        return tool

    def remove(self, name):
        self._tools.pop(name, None)

    def get(self, name):
        return self._tools.get(name)

    def names(self):
        return sorted(self._tools)

    def schemas(self):
        return [self._tools[name].schema() for name in self.names()]

    def execute(self, call):
        tool = self._tools.get(call.name)
        if tool is None:
            return ToolResult(call.call_id, call.name, False, f"unknown tool: {call.name}")
        try:
            output = tool.handler(dict(call.arguments or {}))
        except Exception as exc:
            return ToolResult(call.call_id, call.name, False, f"{type(exc).__name__}: {exc}")
        text = output if isinstance(output, str) else json.dumps(output, ensure_ascii=False)
        return ToolResult(call.call_id, call.name, True, text[:MAX_TOOL_OUTPUT])
