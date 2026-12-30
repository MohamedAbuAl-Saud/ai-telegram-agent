from typing import Protocol, Sequence

from agent.models import LLMResponse, Message


class LLMClient(Protocol):
    def complete(self, messages: Sequence[Message], tools: Sequence[dict]) -> LLMResponse:
        ...
