"""Schemas for AI usage, token optimization, and cost reporting."""

from pydantic import BaseModel


class UsageSummaryResponse(BaseModel):
    org_id: str
    total_requests: int
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int
    total_cost_usd: float = 0.0
    cache_hits: int = 0
    unknown_usage_requests: int = 0
    remaining_credits: int | None = None
    source: str = "nexora_core"
