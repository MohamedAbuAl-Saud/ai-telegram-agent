from agent.errors import LLMError
from llm.gemini import GeminiClient
from llm.scripted import ScriptedClient


def build_llm(settings):
    provider = (settings.llm_provider or "gemini").lower()
    if provider == "gemini":
        return GeminiClient(
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
            timeout=settings.request_timeout,
        )
    if provider == "scripted":
        return ScriptedClient()
    raise LLMError(f"unsupported LLM_PROVIDER: {provider}")
