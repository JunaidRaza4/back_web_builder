"""Template discovery endpoints (proxied from Nexora Core Template Catalog API)."""

from fastapi import APIRouter, Depends, Query, Request

from app.agents.template_retriever import TemplateRetriever
from app.api.dependencies import get_current_user, get_templates_adapter
from app.core.exceptions import AuthorizationError
from app.integrations.nexora.templates import NexoraTemplatesAdapter
from app.schemas.auth import AuthenticatedUser
from app.schemas.templates import TemplateDetail, TemplateSearchResponse

router = APIRouter(prefix="/templates", tags=["Templates"])


@router.get("", response_model=TemplateSearchResponse)
async def search_templates(
    request: Request,
    q: str | None = Query(default=None, max_length=200),
    category: str | None = Query(default=None, max_length=64),
    industry: str | None = Query(default=None, max_length=64),
    style: str | None = Query(default=None, max_length=64),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    user: AuthenticatedUser = Depends(get_current_user),
    adapter: NexoraTemplatesAdapter = Depends(get_templates_adapter),
) -> TemplateSearchResponse:
    if not user.has_permission("templates:read"):
        raise AuthorizationError("Missing permission: templates:read")
    retriever = TemplateRetriever(adapter)
    return await retriever.search(
        user_token=user.raw_token,
        correlation_id=getattr(request.state, "request_id", None),
        q=q,
        category=category,
        industry=industry,
        style=style,
        page=page,
        page_size=page_size,
    )


@router.get("/{template_id}", response_model=TemplateDetail)
async def get_template_detail(
    template_id: str,
    request: Request,
    user: AuthenticatedUser = Depends(get_current_user),
    adapter: NexoraTemplatesAdapter = Depends(get_templates_adapter),
) -> TemplateDetail:
    if not user.has_permission("templates:read"):
        raise AuthorizationError("Missing permission: templates:read")
    retriever = TemplateRetriever(adapter)
    return await retriever.get_by_id(
        template_id,
        user_token=user.raw_token,
        correlation_id=getattr(request.state, "request_id", None),
    )
