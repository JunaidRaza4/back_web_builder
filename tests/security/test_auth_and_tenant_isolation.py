"""Security tests for authentication, authorization, and tenant isolation."""

import os

import respx
from httpx import Response

from app.core.config import get_settings
from tests.conftest import make_jwt


async def test_openapi_bearer_auth_scheme_and_public_routes(client) -> None:
    openapi_resp = await client.get("/openapi.json")
    assert openapi_resp.status_code == 200
    schema = openapi_resp.json()

    # 1. components.securitySchemes.BearerAuth exists
    sec_schemes = schema.get("components", {}).get("securitySchemes", {})
    assert "BearerAuth" in sec_schemes
    assert sec_schemes["BearerAuth"]["type"] == "http"
    assert sec_schemes["BearerAuth"]["scheme"] == "bearer"

    # 2. Protected routes declare BearerAuth; public health/ready do not
    paths = schema["paths"]
    assert "security" not in paths["/api/v1/health"]["get"]
    assert "security" not in paths["/api/v1/ready"]["get"]
    assert {"BearerAuth": []} in paths["/api/v1/templates"]["get"]["security"]
    assert {"BearerAuth": []} in paths["/api/v1/copilot/requests"]["post"]["security"]

    # 3. Swagger UI renders
    docs_resp = await client.get("/docs")
    assert docs_resp.status_code == 200
    assert "SwaggerUIBundle" in docs_resp.text


async def test_invalid_token_rejected_with_401(client) -> None:
    resp = await client.get(
        "/api/v1/templates",
        headers={"Authorization": "Bearer not-a-valid-token"},
    )
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "UNAUTHENTICATED"


@respx.mock
async def test_introspect_auth_mode_intact(client) -> None:
    prev_mode = os.environ.get("AUTH_MODE", "hs256_dev")
    os.environ["AUTH_MODE"] = "introspect"
    get_settings.cache_clear()
    try:
        respx.post("https://core.nexora.test/core/api/auth/introspect").mock(
            return_value=Response(
                200,
                json={
                    "user_id": "introspect_u1",
                    "org_id": "org_introspect",
                    "permissions": ["templates:read"],
                },
            )
        )
        respx.get("https://core.nexora.test/core/api/templates").mock(
            return_value=Response(200, json={"items": [], "page": 1, "page_size": 20, "total": 0})
        )
        resp = await client.get(
            "/api/v1/templates",
            headers={"Authorization": "Bearer opaque-nexora-token"},
        )
        assert resp.status_code == 200
    finally:
        os.environ["AUTH_MODE"] = prev_mode
        get_settings.cache_clear()


async def test_unauthenticated_request_rejected(client) -> None:
    resp = await client.get("/api/v1/templates")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "UNAUTHENTICATED"


async def test_missing_permission_rejected(client) -> None:
    token = make_jwt(permissions=[])
    resp = await client.get("/api/v1/templates", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "FORBIDDEN"


@respx.mock
async def test_cross_tenant_site_access_rejected(client, sample_site_payload) -> None:
    # Site belongs to org_a, but user token is org_b
    respx.get("https://core.nexora.test/core/api/sites/site_123").mock(
        return_value=Response(200, json=sample_site_payload)
    )
    token_org_b = make_jwt(user_id="user_b", org_id="org_b")
    resp = await client.post(
        "/api/v1/copilot/requests",
        headers={"Authorization": f"Bearer {token_org_b}"},
        json={
            "site_id": "site_123",
            "page_id": "page_home",
            "prompt": "Change the hero heading to Hacked",
        },
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "FORBIDDEN"


@respx.mock
async def test_cross_tenant_task_isolation(client, sample_site_payload) -> None:
    respx.get("https://core.nexora.test/core/api/sites/site_123").mock(
        return_value=Response(200, json=sample_site_payload)
    )
    respx.get("https://core.nexora.test/core/api/sites/site_123/pages/page_home").mock(
        return_value=Response(200, json=sample_site_payload["pages"][0])
    )

    token_a = make_jwt(user_id="user_a", org_id="org_a")
    create_resp = await client.post(
        "/api/v1/copilot/requests",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "site_id": "site_123",
            "page_id": "page_home",
            "prompt": "Change the hero heading to Safe Title",
        },
    )
    assert create_resp.status_code == 200
    request_id = create_resp.json()["request_id"]

    # org_b must not be able to read, preview, approve, or reject org_a's task
    token_b = make_jwt(user_id="user_b", org_id="org_b")
    for method, path in [
        ("GET", f"/api/v1/copilot/requests/{request_id}"),
        ("GET", f"/api/v1/copilot/requests/{request_id}/preview"),
        ("POST", f"/api/v1/copilot/requests/{request_id}/approve"),
        ("POST", f"/api/v1/copilot/requests/{request_id}/reject"),
    ]:
        resp = await client.request(method, path, headers={"Authorization": f"Bearer {token_b}"})
        assert resp.status_code == 404
