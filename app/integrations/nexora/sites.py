"""Nexora Core Site, Page, Component & Schema API adapter."""

from typing import Any

from app.integrations.nexora.client import NexoraCoreClient


class NexoraSitesAdapter:
    def __init__(self, client: NexoraCoreClient) -> None:
        self.client = client

    async def get_site(
        self,
        *,
        site_id: str,
        user_token: str,
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        return await self.client.request(
            "GET",
            f"/core/api/sites/{site_id}",
            user_token=user_token,
            correlation_id=correlation_id,
        )

    async def get_page(
        self,
        *,
        site_id: str,
        page_id: str,
        user_token: str,
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        return await self.client.request(
            "GET",
            f"/core/api/sites/{site_id}/pages/{page_id}",
            user_token=user_token,
            correlation_id=correlation_id,
        )

    async def get_component_schemas(
        self,
        *,
        user_token: str,
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        return await self.client.request(
            "GET",
            "/core/api/schemas/components",
            user_token=user_token,
            correlation_id=correlation_id,
        )
