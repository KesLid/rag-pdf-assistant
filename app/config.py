"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
VALID_PROVIDERS = frozenset({"demo", "gemini", "openai"})
DEMO_MODEL_NAME = "extractive-rag-pl-v1"


def _parse_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def _parse_positive_int(value: str | None, default: int, minimum: int = 1) -> int:
    if value is None or not value.strip():
        return default
    try:
        parsed = int(value.strip())
    except ValueError:
        return default
    return max(minimum, parsed)


@dataclass(frozen=True)
class Settings:
    """Immutable application settings sourced from environment variables."""

    llm_provider: str = "demo"
    gemini_api_key: str = ""
    openai_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    openai_model: str = "gpt-4o-mini"
    rate_limit_per_minute: int = 10
    rate_limit_per_day: int = 100
    max_upload_mb: int = 10
    data_dir: str = "data"
    sample_docs_dir: str = "sample_docs"
    auto_load_samples: bool = True
    app_version: str = "1.1.0"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def effective_provider(self) -> str:
        provider = self.llm_provider.strip().lower()
        if provider == "gemini" and self.gemini_api_key.strip():
            return "gemini"
        if provider == "openai" and self.openai_api_key.strip():
            return "openai"
        return "demo"

    @property
    def effective_model(self) -> str:
        provider = self.effective_provider
        if provider == "gemini":
            return self.gemini_model
        if provider == "openai":
            return self.openai_model
        return DEMO_MODEL_NAME

    def resolve_path(self, raw_path: str) -> Path:
        path = Path(raw_path)
        if path.is_absolute():
            return path
        return PROJECT_ROOT / path

    @property
    def data_path(self) -> Path:
        return self.resolve_path(self.data_dir)

    @property
    def sample_docs_path(self) -> Path:
        return self.resolve_path(self.sample_docs_dir)


def get_settings() -> Settings:
    """Read current environment variables and build a Settings instance."""
    raw_provider = os.getenv("LLM_PROVIDER", "demo").strip().lower()
    if raw_provider not in VALID_PROVIDERS:
        raw_provider = "demo"

    return Settings(
        llm_provider=raw_provider,
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip() or "gemini-2.0-flash",
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini",
        rate_limit_per_minute=_parse_positive_int(os.getenv("RATE_LIMIT_PER_MINUTE"), 10),
        rate_limit_per_day=_parse_positive_int(os.getenv("RATE_LIMIT_PER_DAY"), 100),
        max_upload_mb=_parse_positive_int(os.getenv("MAX_UPLOAD_MB"), 10),
        data_dir=os.getenv("DATA_DIR", "data").strip() or "data",
        sample_docs_dir=os.getenv("SAMPLE_DOCS_DIR", "sample_docs").strip() or "sample_docs",
        auto_load_samples=_parse_bool(os.getenv("AUTO_LOAD_SAMPLES"), True),
    )
