"""Nexora Core Editor Action API adapter (apply & undo)."""

from typing import Any

from app.integrations.nexora.client import NexoraCoreClient


class NexoraEditorAdapter:
    def __init__(self, client: NexoraCoreClient) -> None:
        self.client = client

    async def apply_actions(
        self,
        *,
        site_id: str,
        base_revision: int | None,
        actions: list[dict[str, Any]],
        user_token: str,
        idempotency_key: str,
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        return await self.client.request(
            "POST",
            f"/core/api/sites/{site_id}/editor/actions",
            user_token=user_token,
            correlation_id=correlation_id,
            idempotency_key=idempotency_key,
            json_body={
                "base_revision": base_revision,
                "actions": actions,
                "actor": "ai_copilot",
            },
        )

    async def undo_action(
        self,
        *,
        site_id: str,
        undo_token: str,
        user_token: str,
        idempotency_key: str,
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        return await self.client.request(
            "POST",
            f"/core/api/sites/{site_id}/editor/undo",
            user_token=user_token,
            correlation_id=correlation_id,
            idempotency_key=idempotency_key,
            json_body={"undo_token": undo_token},
        )
