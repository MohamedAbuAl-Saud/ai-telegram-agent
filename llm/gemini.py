import requests

from agent.errors import LLMError
from agent.models import LLMResponse, ToolCall

DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"


class GeminiClient:
    def __init__(self, api_key, model="gemini-2.0-flash", timeout=60, base_url=DEFAULT_BASE_URL, session=None):
        if not api_key:
            raise LLMError("GEMINI_API_KEY is missing")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.base_url = base_url.rstrip("/")
        self.session = session or requests.Session()

    def _split_system(self, messages):
        system_parts = []
        contents = []
        for message in messages:
            if message.role == "system":
                system_parts.append(message.content)
            elif message.role == "user":
                contents.append({"role": "user", "parts": [{"text": message.content}]})
            elif message.role == "assistant":
                parts = []
                if message.content:
                    parts.append({"text": message.content})
                for call in message.tool_calls:
                    parts.append({"functionCall": {"name": call.name, "args": call.arguments}})
                contents.append({"role": "model", "parts": parts or [{"text": ""}]})
            elif message.role == "tool":
                contents.append(
                    {
                        "role": "user",
                        "parts": [
                            {
                                "functionResponse": {
                                    "name": message.tool_name or "tool",
                                    "response": {"result": message.content},
                                }
                            }
                        ],
                    }
                )
        return system_parts, contents

    def _tool_payload(self, tools):
        declarations = []
        for tool in tools or []:
            declarations.append(
                {
                    "name": tool["name"],
                    "description": tool.get("description", ""),
                    "parameters": tool.get("parameters") or {"type": "object", "properties": {}},
                }
            )
        return [{"functionDeclarations": declarations}] if declarations else None

    def build_payload(self, messages, tools):
        system_parts, contents = self._split_system(messages)
        payload = {
            "contents": contents,
            "generationConfig": {"temperature": 0.4, "maxOutputTokens": 2048},
        }
        if system_parts:
            payload["systemInstruction"] = {"parts": [{"text": "\n\n".join(system_parts)}]}
        tool_payload = self._tool_payload(tools)
        if tool_payload:
            payload["tools"] = tool_payload
        return payload

    def complete(self, messages, tools):
        url = f"{self.base_url}/models/{self.model}:generateContent"
        response = self.session.post(
            url,
            params={"key": self.api_key},
            json=self.build_payload(messages, tools),
            timeout=self.timeout,
        )
        if response.status_code != 200:
            raise LLMError(f"gemini returned {response.status_code}: {response.text[:300]}")
        data = response.json()
        candidates = data.get("candidates") or []
        if not candidates:
            raise LLMError("gemini returned no candidates")
        parts = candidates[0].get("content", {}).get("parts", [])
        text_chunks = []
        calls = []
        for index, part in enumerate(parts):
            if part.get("text"):
                text_chunks.append(part["text"])
            if "functionCall" in part:
                call = part["functionCall"]
                name = call.get("name", "")
                calls.append(
                    ToolCall(
                        name=name,
                        arguments=call.get("args") or {},
                        call_id=f"call_{index}_{name}",
                    )
                )
        usage = data.get("usageMetadata") or {}
        return LLMResponse(
            text="".join(text_chunks).strip(),
            tool_calls=calls,
            usage={key: value for key, value in usage.items() if isinstance(value, int)},
        )
