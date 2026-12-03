"""OpenAI-compatible cloud LLM adapter (OmniRoute-compatible)."""
from openai import OpenAI

from jarvis.config import Settings


class LLMConfigurationError(RuntimeError):
    pass


class LLMClient:
    def __init__(self, settings: Settings) -> None:
        if not settings.llm_configured:
            raise LLMConfigurationError(
                "Configure LLM_BASE_URL, LLM_API_KEY and LLM_MODEL in your .env file."
            )
        self.model = settings.llm_model
        self.client = OpenAI(
            api_key=settings.llm_api_key,
            base_url=settings.llm_base_url,
            timeout=settings.llm_timeout_seconds,
            max_retries=1,
        )

    def reply(self, messages: list[dict[str, str]]) -> str:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=0.6,
        )
        content = response.choices[0].message.content
        return content.strip() if content else "I couldn't generate a text response."
