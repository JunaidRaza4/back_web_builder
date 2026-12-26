"""Application configuration loaded from environment variables."""

import json
from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime configuration for the Nexora AI Backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_env: Literal["development", "staging", "production", "test"] = "development"
    app_name: str = "nexora-ai-backend"
    app_version: str = "0.1.0"
    api_prefix: str = "/api/v1"
    log_level: str = "INFO"
    enable_docs: bool = True

    # CORS
    cors_allowed_origins: str = "http://localhost:3000,http://localhost:5173"

    # Authentication
    auth_mode: Literal["introspect", "jwks", "hs256_dev"] = "introspect"
    auth_jwt_secret: str = ""
    auth_jwt_algorithm: str = "HS256"
    auth_jwks_url: str = ""
    auth_issuer: str = ""
    auth_audience: str = ""

    # Nexora Core Platform APIs
    nexora_core_base_url: str = ""
    nexora_service_token: str = ""
    nexora_timeout_seconds: float = Field(default=10.0, gt=0)
    nexora_connect_timeout_seconds: float = Field(default=3.0, gt=0)
    nexora_max_retries: int = Field(default=2, ge=0, le=5)

    # LLM Provider Adapter (hosted providers only; mock for dev/test)
    llm_provider: Literal["openai_compatible", "anthropic", "gemini", "mock"] = "mock"
    llm_model: str = ""
    llm_reasoning_model: str = ""
    llm_coding_model: str = ""
    llm_api_key: str = ""
    llm_base_url: str = ""
    llm_timeout_seconds: float = Field(default=25.0, gt=0)
    llm_max_retries: int = Field(default=2, ge=0, le=5)
    llm_max_context_chars: int = Field(default=12000, ge=1000)
    cache_ttl_seconds: int = Field(default=60, ge=0)

    # Hosted LLM Token Cost Tracking (USD per 1K tokens)
    llm_cost_per_1k_input_tokens_usd: float = Field(default=0.0, ge=0.0)
    llm_cost_per_1k_output_tokens_usd: float = Field(default=0.0, ge=0.0)
    llm_model_pricing_json: str = "{}"

    # Image Provider
    image_provider: str = ""
    image_api_key: str = ""

    # AI Task & Audit Storage (separate from Nexora Core DB)
    database_url: str = "sqlite+aiosqlite:///./nexora_ai_tasks.db"

    # Optional Redis & Rate Limiting
    redis_url: str = ""
    rate_limit_requests_per_minute: int = Field(default=30, ge=1)

    @field_validator("cors_allowed_origins")
    @classmethod
    def validate_cors(cls, value: str, info) -> str:
        app_env = info.data.get("app_env", "development")
        origins = [o.strip() for o in value.split(",") if o.strip()]
        if app_env == "production" and "*" in origins:
            raise ValueError("Wildcard '*' CORS origin is forbidden in production.")
        return value

    def get_cors_origins(self) -> list[str]:
        return [o.strip() for o in self.cors_allowed_origins.split(",") if o.strip()]

    @property
    def is_core_configured(self) -> bool:
        return bool(self.nexora_core_base_url.strip())

    @property
    def is_llm_configured(self) -> bool:
        if self.llm_provider == "mock":
            return self.app_env in ("development", "test")
        has_model = bool((self.llm_reasoning_model or self.llm_coding_model or self.llm_model).strip())
        return bool(self.llm_api_key.strip() and has_model)

    def resolve_model_for_route(self, route: Literal["reasoning", "coding"]) -> str:
        if route == "coding" and self.llm_coding_model.strip():
            return self.llm_coding_model.strip()
        if route == "reasoning" and self.llm_reasoning_model.strip():
            return self.llm_reasoning_model.strip()
        return self.llm_model.strip()

    def resolve_pricing_for_model(self, model_name: str) -> tuple[float, float]:
        try:
            pricing_map = json.loads(self.llm_model_pricing_json or "{}")
            if isinstance(pricing_map, dict) and model_name in pricing_map:
                entry = pricing_map[model_name]
                in_val = entry.get("input_per_1k", entry.get("input_per_1k_tokens", self.llm_cost_per_1k_input_tokens_usd))
                out_val = entry.get("output_per_1k", entry.get("output_per_1k_tokens", self.llm_cost_per_1k_output_tokens_usd))
                return float(in_val), float(out_val)
        except Exception:
            pass
        return self.llm_cost_per_1k_input_tokens_usd, self.llm_cost_per_1k_output_tokens_usd


@lru_cache
def get_settings() -> Settings:
    return Settings()
