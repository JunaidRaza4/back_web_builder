"""Shared pytest fixtures, JWT helpers, and mock LLM provider."""

import os
from collections.abc import AsyncGenerator
from typing import Any, TypeVar

import jwt
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel

# Configure deterministic test environment before importing app modules
os.environ["APP_ENV"] = "test"
os.environ["AUTH_MODE"] = "hs256_dev"
os.environ["AUTH_JWT_SECRET"] = "test-secret-key-for-nexora-ai-backend-32b"
os.environ["NEXORA_CORE_BASE_URL"] = "https://core.nexora.test"
os.environ["NEXORA_SERVICE_TOKEN"] = "svc-test-token"
os.environ["LLM_PROVIDER"] = "mock"

from app.core.config import get_settings
from app.integrations.llm.base import LLMProvider, LLMResult
from app.main import create_app
from app.repositories.database import create_tables, dispose_db, init_db

T = TypeVar("T", bound=BaseModel)


class MockLLMProvider(LLMProvider):
    """Deterministic mock LLM provider for automated tests."""

    def __init__(self, responses: dict[type[BaseModel], BaseModel] | None = None) -> None:
        self.responses = responses or {}
        self.calls: int = 0

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        route: str = "reasoning",
    ) -> tuple[T, LLMResult]:
        self.calls += 1
        if response_model not in self.responses:
            raise AssertionError(f"No mock response configured for {response_model.__name__}")
        result_obj = self.responses[response_model]
        return result_obj, LLMResult(  # type: ignore[return-value]
            provider="mock",
            model="mock-model-v1",
            route=route,  # type: ignore[arg-type]
            prompt_tokens=20,
            completion_tokens=22,
            tokens_used=42,
            latency_ms=5,
            estimated_cost_usd=0.0001,
            raw_text=result_obj.model_dump_json(),
        )


def make_jwt(
    *,
    user_id: str = "user_1",
    org_id: str = "org_a",
    permissions: list[str] | None = None,
    roles: list[str] | None = None,
) -> str:
    payload = {
        "sub": user_id,
        "org_id": org_id,
        "permissions": permissions if permissions is not None else ["templates:read", "sites:edit"],
        "roles": roles or [],
    }
    return jwt.encode(payload, os.environ["AUTH_JWT_SECRET"], algorithm="HS256")


@pytest_asyncio.fixture
async def client(tmp_path) -> AsyncGenerator[AsyncClient, None]:
    db_file = tmp_path / "test_tasks.db"
    os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{db_file.as_posix()}"
    get_settings.cache_clear()

    init_db(os.environ["DATABASE_URL"])
    await create_tables()

    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac

    await dispose_db()
    get_settings.cache_clear()


@pytest.fixture
def sample_site_payload() -> dict[str, Any]:
    return {
        "site_id": "site_123",
        "org_id": "org_a",
        "revision": 14,
        "pages": [
            {
                "id": "page_home",
                "title": "Home",
                "components": [
                    {
                        "id": "hero_123",
                        "type": "hero",
                        "props": {
                            "text": "Old Heading",
                            "subheading": "Old Subheading",
                        },
                    },
                    {
                        "id": "cta_01",
                        "type": "button",
                        "props": {
                            "label": "Learn More",
                            "href": "/about",
                        },
                    },
                ],
            }
        ],
    }
