from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolve backend/.env relative to this file so the .env is found regardless of
# the directory uvicorn was launched from.
_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_ENV_PATH),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    host: str = Field(default="127.0.0.1", alias="LEXGUARD_HOST")
    port: int = Field(default=8000, alias="LEXGUARD_PORT")
    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        alias="LEXGUARD_CORS_ORIGINS",
    )

    gemini_api_key: str | None = Field(default=None, alias="GEMINI_API_KEY")
    gemini_model_flash: str = Field(default="gemini-2.0-flash", alias="GEMINI_MODEL_FLASH")
    gemini_model_pro: str = Field(default="gemini-2.5-pro", alias="GEMINI_MODEL_PRO")
    gemini_embed_model: str = Field(default="text-embedding-004", alias="GEMINI_EMBED_MODEL")

    use_vertex: bool = Field(default=False, alias="USE_VERTEX")
    google_cloud_project: str | None = Field(default=None, alias="GOOGLE_CLOUD_PROJECT")
    google_cloud_location: str = Field(default="us-central1", alias="GOOGLE_CLOUD_LOCATION")

    qdrant_url: str | None = Field(default=None, alias="QDRANT_URL")
    qdrant_api_key: str | None = Field(default=None, alias="QDRANT_API_KEY")
    qdrant_collection: str = Field(default="cuad_clauses", alias="QDRANT_COLLECTION")

    max_pdf_bytes: int = Field(default=15 * 1024 * 1024, alias="MAX_PDF_BYTES")
    analyze_rate_per_min: int = Field(default=5, alias="ANALYZE_RATE_PER_MIN")

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
