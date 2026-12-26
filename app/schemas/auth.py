"""Trusted authentication & tenant context schemas."""

from pydantic import BaseModel, Field


class AuthenticatedUser(BaseModel):
    """Trusted identity derived solely from validated token/session."""

    user_id: str
    org_id: str
    tenant_id: str
    roles: list[str] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)
    raw_token: str = Field(repr=False, exclude=True)

    def has_permission(self, permission: str) -> bool:
        if "admin" in self.roles or "owner" in self.roles:
            return True
        return permission in self.permissions
