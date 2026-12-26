"""Content generation endpoint."""

import uuid

from fastapi import APIRouter, Depends, Request

from app.agents.content_agent import ContentAgent
from app.api.dependencies import (
    get_audit_repository,
    get_current_user,
    get_llm_provider,
    get_sites_adapter,
)
from app.integrations.llm.base import LLMProvider
from app.integrations.nexora.sites import NexoraSitesAdapter
from app.repositories.audit_repository import AuditRepository
from app.schemas.auth import AuthenticatedUser
from app.schemas.content import ContentGenerateRequest, ContentGenerateResponse
from app.validators.permission_validator import verify_site_access

router = APIRouter(prefix="/content", tags=["Content"])


@router.post("/generate", response_model=ContentGenerateResponse)
async def generate_content(
    payload: ContentGenerateRequest,
    request: Request,
    user: AuthenticatedUser = Depends(get_current_user),
    sites_adapter: NexoraSitesAdapter = Depends(get_sites_adapter),
    llm_provider: LLMProvider = Depends(get_llm_provider),
    audit_repo: AuditRepository = Depends(get_audit_repository),
) -> ContentGenerateResponse:
    req_id = getattr(request.state, "request_id", None) or f"req_{uuid.uuid4().hex[:16]}"
    site_data = await sites_adapter.get_site(
        site_id=payload.site_id,
        user_token=user.raw_token,
        correlation_id=req_id,
    )
    verify_site_access(user=user, site_data=site_data, required_permission="sites:edit")

    agent = ContentAgent(llm_provider)
    copy_result, llm_meta = await agent.generate_copy(
        content_type=payload.content_type,
        instruction=payload.instruction,
        tone=payload.tone,
        locale=payload.locale,
    )
    await audit_repo.record_event(
        request_id=req_id,
        org_id=user.org_id,
        user_id=user.user_id,
        site_id=payload.site_id,
        event_type="content_generated",
        agent_or_service="ContentAgent",
        llm_provider=llm_meta.provider,
        llm_model=llm_meta.model,
        tokens_used=llm_meta.tokens_used,
        latency_ms=llm_meta.latency_ms,
    )
    return ContentGenerateResponse(
        request_id=req_id,
        generated_text=copy_result.generated_text,
        alternatives=copy_result.alternatives,
        used_llm=True,
    )
