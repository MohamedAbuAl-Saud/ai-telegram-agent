class AgentError(Exception):
    pass


class ToolError(AgentError):
    pass


class LLMError(AgentError):
    pass


class QuotaExceeded(AgentError):
    pass
