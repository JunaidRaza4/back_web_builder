"""Media request endpoint."""

import uuid

from fastapi import APIRouter, Depends, Request

from app.agents.image_agent import ImageAgent
from app.api.dependencies import get_current_user, get_media_adapter, get_sites_adapter
from app.core.config import Settings, get_settings
from app.integrations.nexora.media import NexoraMediaAdapter
from app.integrations.nexora.sites import NexoraSitesAdapter
from app.schemas.auth import AuthenticatedUser
from app.schemas.media import MediaRequestCreate, MediaRequestResponse
from app.validators.permission_validator import verify_site_access

router = APIRouter(prefix="/media", tags=["Media"])


@router.post("/requests", response_model=MediaRequestResponse)
async def create_media_request(
    payload: MediaRequestCreate,
    request: Request,
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    sites_adapter: NexoraSitesAdapter = Depends(get_sites_adapter),
    media_adapter: NexoraMediaAdapter = Depends(get_media_adapter),
) -> MediaRequestResponse:
    req_id = getattr(request.state, "request_id", None) or f"req_{uuid.uuid4().hex[:16]}"
    site_data = await sites_adapter.get_site(
        site_id=payload.site_id,
        user_token=user.raw_token,
        correlation_id=req_id,
    )
    verify_site_access(user=user, site_data=site_data, required_permission="sites:edit")

    agent = ImageAgent(settings=settings, media_adapter=media_adapter)
    assets = await agent.handle_request(
        site_id=payload.site_id,
        action=payload.action,
        prompt=payload.prompt,
        aspect_ratio=payload.aspect_ratio,
        user_token=user.raw_token,
        correlation_id=req_id,
    )
    return MediaRequestResponse(request_id=req_id, assets=assets)
