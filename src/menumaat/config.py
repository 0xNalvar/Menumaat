"""Runtime configuration loaded from environment variables."""

from __future__ import annotations

import os
from functools import lru_cache

from pydantic import BaseModel, Field
from dotenv import load_dotenv

load_dotenv()


class Settings(BaseModel):
    anthropic_api_key: str = Field(default="", alias="ANTHROPIC_API_KEY")
    llm_model: str = Field(default="claude-sonnet-4-6", alias="MENUMAAT_LLM_MODEL")
    search_provider: str = Field(default="duckduckgo", alias="MENUMAAT_SEARCH_PROVIDER")
    serper_api_key: str = Field(default="", alias="SERPER_API_KEY")
    fetch_timeout: int = Field(default=10, alias="MENUMAAT_FETCH_TIMEOUT")
    search_max_results: int = Field(default=10, alias="MENUMAAT_SEARCH_MAX_RESULTS")
    min_recipe_confidence: float = Field(default=0.5, alias="MENUMAAT_MIN_RECIPE_CONFIDENCE")

    model_config = {"populate_by_name": True}

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            ANTHROPIC_API_KEY=os.getenv("ANTHROPIC_API_KEY", ""),
            MENUMAAT_LLM_MODEL=os.getenv("MENUMAAT_LLM_MODEL", "claude-sonnet-4-6"),
            MENUMAAT_SEARCH_PROVIDER=os.getenv("MENUMAAT_SEARCH_PROVIDER", "duckduckgo"),
            SERPER_API_KEY=os.getenv("SERPER_API_KEY", ""),
            MENUMAAT_FETCH_TIMEOUT=int(os.getenv("MENUMAAT_FETCH_TIMEOUT", "10")),
            MENUMAAT_SEARCH_MAX_RESULTS=int(os.getenv("MENUMAAT_SEARCH_MAX_RESULTS", "10")),
            MENUMAAT_MIN_RECIPE_CONFIDENCE=float(
                os.getenv("MENUMAAT_MIN_RECIPE_CONFIDENCE", "0.5")
            ),
        )

    @property
    def has_llm(self) -> bool:
        return bool(self.anthropic_api_key)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings.from_env()
