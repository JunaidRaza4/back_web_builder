"""Root API router assembling all versioned endpoints."""

from fastapi import APIRouter

from app.api.v1 import content, copilot, health, media, seo, templates, usage

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(templates.router)
api_router.include_router(copilot.router)
api_router.include_router(content.router)
api_router.include_router(media.router)
api_router.include_router(seo.router)
api_router.include_router(usage.router)
