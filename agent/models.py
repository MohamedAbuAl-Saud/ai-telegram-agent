from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ToolCall:
    name: str
    arguments: Dict[str, Any] = field(default_factory=dict)
    call_id: str = ""


@dataclass
class Message:
    role: str
    content: str = ""
    tool_calls: List[ToolCall] = field(default_factory=list)
    tool_name: Optional[str] = None
    tool_call_id: Optional[str] = None

    def to_dict(self):
        payload = {"role": self.role, "content": self.content}
        if self.tool_calls:
            payload["tool_calls"] = [
                {"name": call.name, "arguments": call.arguments, "call_id": call.call_id}
                for call in self.tool_calls
            ]
        if self.tool_name:
            payload["tool_name"] = self.tool_name
        if self.tool_call_id:
            payload["tool_call_id"] = self.tool_call_id
        return payload


@dataclass
class ToolResult:
    call_id: str
    name: str
    ok: bool
    content: str


@dataclass
class LLMResponse:
    text: str = ""
    tool_calls: List[ToolCall] = field(default_factory=list)
    usage: Dict[str, int] = field(default_factory=dict)


@dataclass
class AgentTurn:
    reply: str
    tool_results: List[ToolResult] = field(default_factory=list)
    steps: int = 0
    stopped_reason: str = "final"
    transcript: List[Message] = field(default_factory=list)
