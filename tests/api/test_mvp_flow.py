"""End-to-end API tests for health, templates, and the Copilot MVP lifecycle."""

import respx
from httpx import Response

from tests.conftest import make_jwt


async def test_health_and_readiness(client) -> None:
    health = await client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    ready = await client.get("/api/v1/ready")
    assert ready.status_code == 200
    assert ready.json()["checks"]["database"] == "ok"


@respx.mock
async def test_template_retrieval_from_core_catalog(client) -> None:
    respx.get("https://core.nexora.test/core/api/templates").mock(
        return_value=Response(
            200,
            json={
                "items": [
                    {
                        "template_id": "tpl_saas_01",
                        "name": "SaaS Launchpad",
                        "category": "saas",
                        "tags": ["startup"],
                    }
                ],
                "page": 1,
                "page_size": 20,
                "total": 1,
            },
        )
    )
    token = make_jwt()
    resp = await client.get(
        "/api/v1/templates?category=saas",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["items"][0]["template_id"] == "tpl_saas_01"


@respx.mock
async def test_copilot_mvp_approve_idempotency_and_undo(client, sample_site_payload) -> None:
    respx.get("https://core.nexora.test/core/api/sites/site_123").mock(
        return_value=Response(200, json=sample_site_payload)
    )
    respx.get("https://core.nexora.test/core/api/sites/site_123/pages/page_home").mock(
        return_value=Response(200, json=sample_site_payload["pages"][0])
    )
    apply_route = respx.post("https://core.nexora.test/core/api/sites/site_123/editor/actions").mock(
        return_value=Response(200, json={"new_revision": 15, "undo_token": "undo_tok_99"})
    )
    undo_route = respx.post("https://core.nexora.test/core/api/sites/site_123/editor/undo").mock(
        return_value=Response(200, json={"new_revision": 16})
    )

    token = make_jwt()
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Submit deterministic Copilot instruction
    create_resp = await client.post(
        "/api/v1/copilot/requests",
        headers=headers,
        json={
            "site_id": "site_123",
            "page_id": "page_home",
            "prompt": "Change the hero heading to Welcome to Nexora",
            "locale": "en",
        },
    )
    assert create_resp.status_code == 200
    body = create_resp.json()
    request_id = body["request_id"]
    assert body["status"] == "awaiting_approval"
    assert body["used_llm"] is False
    assert body["proposed_actions"][0]["after"] == "Welcome to Nexora"
    assert not apply_route.called

    # 2. Preview diff
    preview_resp = await client.get(f"/api/v1/copilot/requests/{request_id}/preview", headers=headers)
    assert preview_resp.status_code == 200
    assert preview_resp.json()["diffs"][0]["before"] == "Old Heading"
    assert preview_resp.json()["diffs"][0]["after"] == "Welcome to Nexora"

    # 3. Approve & Apply
    approve_resp = await client.post(
        f"/api/v1/copilot/requests/{request_id}/approve",
        headers=headers,
        json={"expected_base_revision": 14},
    )
    assert approve_resp.status_code == 200
    assert approve_resp.json()["status"] == "applied"
    assert approve_resp.json()["new_revision"] == 15
    assert approve_resp.json()["can_undo"] is True
    assert apply_route.call_count == 1

    # 4. Duplicate approval is idempotent (does NOT call Core Editor API again)
    dup_resp = await client.post(
        f"/api/v1/copilot/requests/{request_id}/approve",
        headers=headers,
        json={"expected_base_revision": 14},
    )
    assert dup_resp.status_code == 200
    assert dup_resp.json()["status"] == "applied"
    assert apply_route.call_count == 1

    # 5. Undo via Core Editor API
    undo_resp = await client.post(f"/api/v1/copilot/requests/{request_id}/undo", headers=headers)
    assert undo_resp.status_code == 200
    assert undo_resp.json()["status"] == "undone"
    assert undo_resp.json()["new_revision"] == 16
    assert undo_route.call_count == 1


@respx.mock
async def test_copilot_reject_and_core_failure_handling(client, sample_site_payload) -> None:
    respx.get("https://core.nexora.test/core/api/sites/site_123").mock(
        return_value=Response(200, json=sample_site_payload)
    )
    respx.get("https://core.nexora.test/core/api/sites/site_123/pages/page_home").mock(
        return_value=Response(200, json=sample_site_payload["pages"][0])
    )
    token = make_jwt()
    headers = {"Authorization": f"Bearer {token}"}

    create_resp = await client.post(
        "/api/v1/copilot/requests",
        headers=headers,
        json={
            "site_id": "site_123",
            "page_id": "page_home",
            "prompt": "Change the hero heading to Rejected Title",
        },
    )
    req_id = create_resp.json()["request_id"]

    reject_resp = await client.post(
        f"/api/v1/copilot/requests/{req_id}/reject",
        headers=headers,
        json={"reason": "Not needed"},
    )
    assert reject_resp.status_code == 200
    assert reject_resp.json()["status"] == "rejected"

    # Cannot approve after rejection
    approve_after_reject = await client.post(
        f"/api/v1/copilot/requests/{req_id}/approve",
        headers=headers,
        json={},
    )
    assert approve_after_reject.status_code == 409


@respx.mock
async def test_core_api_failure_returns_502_and_marks_failed(client, sample_site_payload) -> None:
    respx.get("https://core.nexora.test/core/api/sites/site_123").mock(
        return_value=Response(200, json=sample_site_payload)
    )
    respx.get("https://core.nexora.test/core/api/sites/site_123/pages/page_home").mock(
        return_value=Response(200, json=sample_site_payload["pages"][0])
    )
    respx.post("https://core.nexora.test/core/api/sites/site_123/editor/actions").mock(
        return_value=Response(503, json={"message": "Editor service down"})
    )
    respx.get("https://core.nexora.test/core/api/orgs/org_a/usage").mock(
        return_value=Response(200, json={"remaining_credits": 100})
    )

    token = make_jwt()
    headers = {"Authorization": f"Bearer {token}"}
    create_resp = await client.post(
        "/api/v1/copilot/requests",
        headers=headers,
        json={
            "site_id": "site_123",
            "page_id": "page_home",
            "prompt": "Change the hero heading to New Title",
        },
    )
    req_id = create_resp.json()["request_id"]

    approve_resp = await client.post(
        f"/api/v1/copilot/requests/{req_id}/approve",
        headers=headers,
        json={},
    )
    assert approve_resp.status_code == 502
    assert approve_resp.json()["error"]["code"] == "UPSTREAM_ERROR"

    status_resp = await client.get(f"/api/v1/copilot/requests/{req_id}", headers=headers)
    assert status_resp.status_code == 200
    assert status_resp.json()["status"] == "failed"

    usage_resp = await client.get("/api/v1/usage", headers=headers)
    assert usage_resp.status_code == 200
    assert usage_resp.json()["total_requests"] >= 1
