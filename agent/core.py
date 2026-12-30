from agent.models import AgentTurn, Message
from agent.prompts import build_system_prompt

FALLBACK_REPLY = "Sorry, I could not finish that request. Try wording it differently."


class AgentLoop:
    def __init__(self, llm, tools, memory, max_steps=6, history_limit=12, fallback_reply=FALLBACK_REPLY):
        self.llm = llm
        self.tools = tools
        self.memory = memory
        self.max_steps = max(1, int(max_steps))
        self.history_limit = max(0, int(history_limit))
        self.fallback_reply = fallback_reply

    def build_messages(self, user_id, text):
        messages = [Message(role="system", content=build_system_prompt(self.memory.facts(user_id)))]
        messages.extend(self.memory.history(user_id, limit=self.history_limit))
        messages.append(Message(role="user", content=text))
        return messages

    def run(self, user_id, text):
        text = (text or "").strip()
        if not text:
            raise ValueError("empty message")
        messages = self.build_messages(user_id, text)
        self.memory.append(user_id, "user", text)
        tool_results = []
        reply = ""
        steps = 0
        stopped_reason = "max_steps"
        for step in range(1, self.max_steps + 1):
            steps = step
            response = self.llm.complete(messages, self.tools.schemas())
            if response.text:
                reply = response.text.strip()
            if not response.tool_calls:
                stopped_reason = "final"
                break
            messages.append(Message(role="assistant", content=response.text, tool_calls=response.tool_calls))
            for call in response.tool_calls:
                result = self.tools.execute(call)
                tool_results.append(result)
                messages.append(
                    Message(role="tool", content=result.content, tool_name=result.name, tool_call_id=result.call_id)
                )
        if not reply:
            reply = self.fallback_reply
            stopped_reason = "fallback"
        self.memory.append(user_id, "assistant", reply)
        return AgentTurn(
            reply=reply,
            tool_results=tool_results,
            steps=steps,
            stopped_reason=stopped_reason,
            transcript=messages,
        )
