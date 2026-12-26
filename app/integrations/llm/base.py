"""Abstract LLM provider protocol, model routes, and normalized response types."""

from typing import Literal, Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)
ModelRoute = Literal["reasoning", "coding"]


class LLMResult(BaseModel):
    """Normalized LLM invocation metadata, token usage, and infrastructure cost."""

    provider: str
    model: str
    route: ModelRoute = "reasoning"
    usage_known: bool = True
    prompt_tokens: int | None = 0
    completion_tokens: int | None = 0
    raw_candidate_tokens: int | None = None
    thinking_tokens: int | None = None
    tokens_used: int | None = 0
    latency_ms: int = 0
    estimated_cost_usd: float | None = 0.0
    raw_text: str = ""


class LLMProvider(Protocol):
    """Provider-independent interface for structured LLM calls."""

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        route: ModelRoute = "reasoning",
    ) -> tuple[T, LLMResult]:
        ...
