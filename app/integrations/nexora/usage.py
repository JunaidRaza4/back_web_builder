"""Nexora Core Usage & Credits API adapter."""

from typing import Any

from app.integrations.nexora.client import NexoraCoreClient


class NexoraUsageAdapter:
    def __init__(self, client: NexoraCoreClient) -> None:
        self.client = client

    async def get_org_usage(
        self,
        *,
        org_id: str,
        user_token: str,
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        return await self.client.request(
            "GET",
            f"/core/api/orgs/{org_id}/usage",
            user_token=user_token,
            correlation_id=correlation_id,
        )

    async def report_usage(
        self,
        *,
        org_id: str,
        user_id: str,
        request_id: str,
        tokens_used: int,
        action_type: str,
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        return await self.client.request(
            "POST",
            f"/core/api/orgs/{org_id}/usage/consume",
            use_service_token=True,
            correlation_id=correlation_id,
            idempotency_key=f"usage-{request_id}",
            json_body={
                "user_id": user_id,
                "request_id": request_id,
                "tokens_used": tokens_used,
                "action_type": action_type,
            },
        )
