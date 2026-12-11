from functools import lru_cache
from typing import List, Optional

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = "GatherCart"
    environment: str = "development"
    secret_key: str = Field(
        default="dev-secret-key-change-in-production-at-least-32-chars",
        validation_alias=AliasChoices("JWT_SECRET_KEY", "SECRET_KEY"),
    )
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    database_url: str = "sqlite:///./gathercart.db"
    redis_url: str = "redis://localhost:6379/0"

    frontend_url: Optional[str] = None
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Supabase Storage (optional in local dev; required for cloud media uploads)
    supabase_url: Optional[str] = None
    supabase_service_role_key: Optional[str] = None
    supabase_storage_bucket: str = "product-media"
    supabase_private_bucket: str = "receipt-evidence"

    rate_limit_requests_per_minute: int = 120
    max_upload_bytes: int = 5 * 1024 * 1024  # 5 MB

    # NVIDIA Nemotron AI Agent Configuration (never hardcode keys)
    nvidia_api_key: Optional[str] = None
    nvidia_base_url: str = "https://integrate.api.nvidia.com/v1"
    nvidia_model: str = "nvidia/llama-3.1-nemotron-70b-instruct"
    nvidia_timeout: float = 25.0
    nvidia_max_retries: int = 2

    # Web Search Providers (Tavily, Brave, DuckDuckGo)
    tavily_api_key: Optional[str] = None
    brave_api_key: Optional[str] = None
    ddg_enabled: bool = True

    web_search_max_queries: int = 20
    web_search_max_results_per_query: int = 10
    web_search_cache_ttl_hours: int = 24
    web_search_timeout_seconds: float = 10.0
    web_search_max_retries: int = 2

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def normalized_database_url(self) -> str:
        url = self.database_url.strip()
        if url.startswith("postgres://"):
            url = "postgresql+psycopg://" + url[len("postgres://") :]
        elif url.startswith("postgresql://") and "+psycopg" not in url:
            url = "postgresql+psycopg://" + url[len("postgresql://") :]

        if url.startswith("postgresql+psycopg://") and "supabase" in url and "sslmode=" not in url:
            sep = "&" if "?" in url else "?"
            url = f"{url}{sep}sslmode=require"
        return url

    @property
    def cors_origin_list(self) -> List[str]:
        origins = []
        for raw in self.cors_origins.split(","):
            cleaned = raw.strip().rstrip("/")
            if cleaned and cleaned != "*":
                origins.append(cleaned)
        if self.frontend_url:
            cleaned_fe = self.frontend_url.strip().rstrip("/")
            if cleaned_fe and cleaned_fe != "*" and cleaned_fe not in origins:
                origins.append(cleaned_fe)
        return origins


@lru_cache
def get_settings() -> Settings:
    return Settings()
