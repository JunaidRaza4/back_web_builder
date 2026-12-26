"""Authentication & trusted tenant context extraction."""

from typing import Any

import jwt
from jwt import PyJWKClient

from app.core.config import Settings
from app.core.exceptions import AuthenticationError, IntegrationNotConfiguredError
from app.schemas.auth import AuthenticatedUser


async def authenticate_bearer_token(
    *,
    authorization_header: str | None,
    settings: Settings,
    introspect_fn: Any | None = None,
) -> AuthenticatedUser:
    """Validate incoming Bearer token and return trusted user/tenant context."""
    if not authorization_header or not authorization_header.startswith("Bearer "):
        raise AuthenticationError("Missing or malformed Authorization Bearer token.")

    token = authorization_header.removeprefix("Bearer ").strip()
    if not token:
        raise AuthenticationError("Empty Bearer token.")

    if settings.auth_mode == "hs256_dev":
        if settings.app_env not in ("development", "test"):
            raise AuthenticationError("hs256_dev auth mode is forbidden outside development/test.")
        if not settings.auth_jwt_secret:
            raise IntegrationNotConfiguredError("AUTH_JWT_SECRET")
        claims = _decode_jwt(
            token=token,
            key=settings.auth_jwt_secret,
            algorithms=[settings.auth_jwt_algorithm],
            issuer=settings.auth_issuer or None,
            audience=settings.auth_audience or None,
        )
        return _user_from_claims(claims, raw_token=token)

    if settings.auth_mode == "jwks":
        if not settings.auth_jwks_url:
            raise IntegrationNotConfiguredError("AUTH_JWKS_URL")
        try:
            jwk_client = PyJWKClient(settings.auth_jwks_url)
            signing_key = jwk_client.get_signing_key_from_jwt(token)
        except Exception as exc:
            raise AuthenticationError("Failed to verify token signing key.") from exc
        claims = _decode_jwt(
            token=token,
            key=signing_key.key,
            algorithms=["RS256", "ES256"],
            issuer=settings.auth_issuer or None,
            audience=settings.auth_audience or None,
        )
        return _user_from_claims(claims, raw_token=token)

    # Default: "introspect" via Nexora Core Auth API
    if introspect_fn is None:
        raise IntegrationNotConfiguredError("Nexora Auth Introspection")
    return await introspect_fn(token)


def _decode_jwt(
    *,
    token: str,
    key: Any,
    algorithms: list[str],
    issuer: str | None,
    audience: str | None,
) -> dict[str, Any]:
    try:
        options = {"verify_aud": bool(audience), "verify_iss": bool(issuer)}
        return jwt.decode(
            token,
            key=key,
            algorithms=algorithms,
            issuer=issuer,
            audience=audience,
            options=options,
        )
    except jwt.PyJWTError as exc:
        raise AuthenticationError("Invalid or expired authentication token.") from exc


def _user_from_claims(claims: dict[str, Any], *, raw_token: str) -> AuthenticatedUser:
    user_id = claims.get("sub") or claims.get("user_id")
    org_id = claims.get("org_id") or claims.get("tenant_id")
    if not user_id or not org_id:
        raise AuthenticationError("Token missing required subject or organization claims.")
    return AuthenticatedUser(
        user_id=str(user_id),
        org_id=str(org_id),
        tenant_id=str(claims.get("tenant_id") or org_id),
        roles=list(claims.get("roles") or []),
        permissions=list(claims.get("permissions") or []),
        raw_token=raw_token,
    )
