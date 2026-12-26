"""AI usage and credits endpoint."""

from fastapi import APIRouter, Depends, Request

from app.api.dependencies import get_audit_repository, get_current_user, get_usage_adapter
from app.core.exceptions import IntegrationNotConfiguredError
from app.integrations.nexora.usage import NexoraUsageAdapter
from app.repositories.audit_repository import AuditRepository
from app.schemas.auth import AuthenticatedUser
from app.schemas.usage import UsageSummaryResponse

router = APIRouter(prefix="/usage", tags=["Usage"])


@router.get("", response_model=UsageSummaryResponse)
async def get_usage(
    request: Request,
    user: AuthenticatedUser = Depends(get_current_user),
    usage_adapter: NexoraUsageAdapter = Depends(get_usage_adapter),
    audit_repo: AuditRepository = Depends(get_audit_repository),
) -> UsageSummaryResponse:
    totals = await audit_repo.get_org_usage_totals(org_id=user.org_id)
    remaining_credits: int | None = None
    source = "ai_audit_only"
    try:
        core_usage = await usage_adapter.get_org_usage(
            org_id=user.org_id,
            user_token=user.raw_token,
            correlation_id=getattr(request.state, "request_id", None),
        )
        remaining_credits = core_usage.get("remaining_credits")
        source = "nexora_core"
    except IntegrationNotConfiguredError:
        pass

    return UsageSummaryResponse(
        org_id=user.org_id,
        total_requests=int(totals["total_requests"]),
        prompt_tokens=int(totals["prompt_tokens"]),
        completion_tokens=int(totals["completion_tokens"]),
        total_tokens=int(totals["total_tokens"]),
        total_cost_usd=float(totals["total_cost_usd"]),
        cache_hits=int(totals["cache_hits"]),
        unknown_usage_requests=int(totals["unknown_usage_requests"]),
        remaining_credits=remaining_credits,
        source=source,
    )
