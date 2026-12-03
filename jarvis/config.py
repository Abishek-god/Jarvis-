"""Application configuration loaded from environment variables."""
from dataclasses import dataclass
import os

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    app_name: str
    llm_base_url: str
    llm_api_key: str
    llm_model: str
    deepgram_api_key: str
    llm_timeout_seconds: int = 45

    @property
    def llm_configured(self) -> bool:
        return bool(self.llm_base_url and self.llm_api_key and self.llm_model)


def load_settings() -> Settings:
    load_dotenv()
    return Settings(
        app_name=os.getenv("JARVIS_NAME", "JARVIS AI"),
        llm_base_url=os.getenv("LLM_BASE_URL", "").strip(),
        llm_api_key=os.getenv("LLM_API_KEY", "").strip(),
        llm_model=os.getenv("LLM_MODEL", "").strip(),
        deepgram_api_key=os.getenv("DEEPGRAM_API_KEY", "").strip(),
        llm_timeout_seconds=int(os.getenv("LLM_TIMEOUT_SECONDS", "45")),
    )
