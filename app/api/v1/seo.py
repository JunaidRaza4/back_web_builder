"""SEO suggestions endpoint."""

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
from app.schemas.content import SeoSuggestionsRequest, SeoSuggestionsResponse
from app.validators.permission_validator import verify_site_access

router = APIRouter(prefix="/seo", tags=["SEO"])


@router.post("/suggestions", response_model=SeoSuggestionsResponse)
async def suggest_seo(
    payload: SeoSuggestionsRequest,
    request: Request,
    user: AuthenticatedUser = Depends(get_current_user),
    sites_adapter: NexoraSitesAdapter = Depends(get_sites_adapter),
    llm_provider: LLMProvider = Depends(get_llm_provider),
    audit_repo: AuditRepository = Depends(get_audit_repository),
) -> SeoSuggestionsResponse:
    req_id = getattr(request.state, "request_id", None) or f"req_{uuid.uuid4().hex[:16]}"
    site_data = await sites_adapter.get_site(
        site_id=payload.site_id,
        user_token=user.raw_token,
        correlation_id=req_id,
    )
    verify_site_access(user=user, site_data=site_data, required_permission="sites:edit")
    page_data = await sites_adapter.get_page(
        site_id=payload.site_id,
        page_id=payload.page_id,
        user_token=user.raw_token,
        correlation_id=req_id,
    )

    agent = ContentAgent(llm_provider)
    seo, llm_meta = await agent.suggest_seo(
        page_title=str(page_data.get("title") or payload.page_id),
        page_summary=str(page_data.get("summary") or ""),
        locale=payload.locale,
    )
    await audit_repo.record_event(
        request_id=req_id,
        org_id=user.org_id,
        user_id=user.user_id,
        site_id=payload.site_id,
        event_type="seo_suggested",
        agent_or_service="ContentAgent",
        llm_provider=llm_meta.provider,
        llm_model=llm_meta.model,
        tokens_used=llm_meta.tokens_used,
        latency_ms=llm_meta.latency_ms,
    )
    return SeoSuggestionsResponse(
        request_id=req_id,
        title=seo.title,
        meta_description=seo.meta_description,
        keywords=seo.keywords,
    )
