"""Tenant isolation and site-level permission validation."""

from typing import Any

from app.core.exceptions import AuthorizationError
from app.schemas.auth import AuthenticatedUser


def verify_site_access(
    *,
    user: AuthenticatedUser,
    site_data: dict[str, Any],
    required_permission: str = "sites:edit",
) -> None:
    """Enforce tenant isolation and permission checks against verified site metadata."""
    if not user.has_permission(required_permission):
        raise AuthorizationError(f"Missing required permission: {required_permission}")

    site_org_id = site_data.get("org_id") or site_data.get("tenant_id")
    if site_org_id and str(site_org_id) != user.org_id:
        raise AuthorizationError("Cross-tenant site access is forbidden.")
