"""OpenAI-compatible cloud LLM and computer-use agent adapter."""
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

    def reply(self, messages: list[dict[str, str]], approval_callback=None) -> str:
        """Answer normally or use bounded desktop tools with GUI-mediated approvals."""
        from jarvis.agent import run_computer_agent
        return run_computer_agent(
            self.client, self.model, messages, max_steps=8,
            approval_callback=approval_callback,
        )
