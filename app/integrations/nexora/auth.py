"""Nexora Core Auth & Permission adapter."""

from app.integrations.nexora.client import NexoraCoreClient
from app.schemas.auth import AuthenticatedUser


class NexoraAuthAdapter:
    def __init__(self, client: NexoraCoreClient) -> None:
        self.client = client

    async def introspect_token(
        self, token: str, *, correlation_id: str | None = None
    ) -> AuthenticatedUser:
        data = await self.client.request(
            "POST",
            "/core/api/auth/introspect",
            use_service_token=True,
            correlation_id=correlation_id,
            json_body={"token": token},
        )
        return AuthenticatedUser(
            user_id=str(data["user_id"]),
            org_id=str(data["org_id"]),
            tenant_id=str(data.get("tenant_id") or data["org_id"]),
            roles=list(data.get("roles") or []),
            permissions=list(data.get("permissions") or []),
            raw_token=token,
        )
