"""Nexora Core Media API adapter."""

from typing import Any

from app.integrations.nexora.client import NexoraCoreClient


class NexoraMediaAdapter:
    def __init__(self, client: NexoraCoreClient) -> None:
        self.client = client

    async def import_media(
        self,
        *,
        site_id: str,
        source_url: str,
        alt_text: str | None,
        user_token: str,
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        return await self.client.request(
            "POST",
            "/core/api/media/import",
            user_token=user_token,
            correlation_id=correlation_id,
            json_body={
                "site_id": site_id,
                "source_url": source_url,
                "alt_text": alt_text,
            },
        )
