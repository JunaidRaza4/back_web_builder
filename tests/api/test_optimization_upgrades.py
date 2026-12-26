"""Tests for optimization upgrades: caching, batching, template-first generation, proposal edit, and cost tracking."""

import respx
from httpx import Response

from app.agents.template_retriever import TemplateRetriever
from app.api.dependencies import get_llm_provider
from app.main import create_app
from app.orchestrator.context_optimizer import prune_pages_context
from app.schemas.actions import (
    ActionProposal,
    ActionTarget,
    PlannedPage,
    PlannedSection,
    ProposedAction,
    RequirementAnalysis,
    WebsitePlan,
)
from app.schemas.templates import TemplateSummary
from tests.conftest import MockLLMProvider, make_jwt


def test_deterministic_template_ranking_and_context_pruning(sample_site_payload) -> None:
    templates = [
        TemplateSummary(template_id="tpl_blog", name="Personal Blog", industry="media", style="minimal"),
        TemplateSummary(template_id="tpl_bakery", name="Artisan Bakery", industry="bakery", style="warm", tags=["menu"]),
    ]
    ranked = TemplateRetriever.rank_templates(templates, business_type="bakery", style="warm", keywords=["menu"])
    assert ranked[0].template_id == "tpl_bakery"

    pages = {"page_home": sample_site_payload["pages"][0], "page_about": {"id": "page_about", "components": []}}
    pruned = prune_pages_context(pages, preferred_page_id="page_home", preferred_component_id="hero_123")
    assert list(pruned.keys()) == ["page_home"]
    assert len(pruned["page_home"]["components"]) == 1
    assert pruned["page_home"]["components"][0]["id"] == "hero_123"


@respx.mock
async def test_batch_copilot_and_user_preview_edit_approve_save(client, sample_site_payload) -> None:
    site_route = respx.get("https://core.nexora.test/core/api/sites/site_123").mock(
        return_value=Response(200, json=sample_site_payload)
    )
    respx.get("https://core.nexora.test/core/api/sites/site_123/pages/page_home").mock(
        return_value=Response(200, json=sample_site_payload["pages"][0])
    )
    apply_route = respx.post("https://core.nexora.test/core/api/sites/site_123/editor/actions").mock(
        return_value=Response(200, json={"new_revision": 15, "undo_token": "undo_batch_1"})
    )

    token = make_jwt()
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Batched deterministic edits: 1 Core site fetch, 0 LLM calls
    batch_resp = await client.post(
        "/api/v1/copilot/batch",
        headers=headers,
        json={
            "site_id": "site_123",
            "page_id": "page_home",
            "prompts": [
                "Change the hero heading to Freshly Baked",
                "Set cta label to Order Now",
            ],
        },
    )
    assert batch_resp.status_code == 200
    data = batch_resp.json()
    assert data["used_llm"] is False
    assert len(data["proposed_actions"]) == 2
    assert site_route.call_count == 1
    req_id = data["request_id"]

    # 2. User edits the previewed proposal before approving
    patch_resp = await client.patch(
        f"/api/v1/copilot/requests/{req_id}/proposal",
        headers=headers,
        json={
            "summary": "User-refined bakery hero",
            "proposed_actions": [
                {
                    "action": "update_component_property",
                    "target": {"page_id": "page_home", "component_id": "hero_123"},
                    "property": "text",
                    "before": "Old Heading",
                    "after": "Artisan Sourdough Daily",
                }
            ],
        },
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["proposed_actions"][0]["after"] == "Artisan Sourdough Daily"

    # 3. Approve & save via Core Editor API
    approve_resp = await client.post(
        f"/api/v1/copilot/requests/{req_id}/approve",
        headers=headers,
        json={"expected_base_revision": 14},
    )
    assert approve_resp.status_code == 200
    assert approve_resp.json()["status"] == "applied"
    assert apply_route.call_count == 1


@respx.mock
async def test_template_first_generation_and_llm_proposal_cache(client, sample_site_payload) -> None:
    respx.get("https://core.nexora.test/core/api/templates").mock(
        return_value=Response(
            200,
            json={
                "items": [
                    {"template_id": "tpl_bakery_01", "name": "Artisan Bakery", "industry": "bakery", "style": "warm"}
                ],
                "page": 1,
                "page_size": 20,
                "total": 1,
            },
        )
    )
    respx.get("https://core.nexora.test/core/api/sites/site_123").mock(
        return_value=Response(200, json=sample_site_payload)
    )
    respx.get("https://core.nexora.test/core/api/sites/site_123/pages/page_home").mock(
        return_value=Response(200, json=sample_site_payload["pages"][0])
    )
    respx.get("https://core.nexora.test/core/api/orgs/org_a/usage").mock(
        return_value=Response(200, json={"remaining_credits": 500})
    )

    mock_llm = MockLLMProvider(
        responses={
            RequirementAnalysis: RequirementAnalysis(
                business_type="bakery",
                goals=["Sell bread"],
                required_pages=["home"],
                preferred_style="warm",
            ),
            WebsitePlan: WebsitePlan(
                recommended_template_ids=["tpl_bakery_01"],
                pages=[
                    PlannedPage(
                        slug="/",
                        title="Home",
                        sections=[PlannedSection(section_type="hero", component_type="hero", purpose="Headline")],
                    )
                ],
            ),
            ActionProposal: ActionProposal(
                summary="Warm bakery tone",
                proposed_actions=[
                    ProposedAction(
                        action="update_component_property",
                        target=ActionTarget(page_id="page_home", component_id="hero_123"),
                        property="text",
                        before="Old Heading",
                        after="Warm Artisan Loaves",
                    )
                ],
            ),
        }
    )

    # Override dependency on the active FastAPI app
    app = client._transport.app
    app.dependency_overrides[get_llm_provider] = lambda: mock_llm

    try:
        token = make_jwt()
        headers = {"Authorization": f"Bearer {token}"}

        # 1. Template-first generation
        gen_resp = await client.post(
            "/api/v1/copilot/generate",
            headers=headers,
            json={"business_brief": "Create a warm website for my local bakery"},
        )
        assert gen_resp.status_code == 200
        gen_data = gen_resp.json()
        assert gen_data["status"] == "awaiting_approval"
        assert gen_data["website_plan"]["recommended_template_ids"] == ["tpl_bakery_01"]

        # 2. First LLM edit hits mock_llm; second identical edit hits cache (0 extra LLM calls)
        calls_before = mock_llm.calls
        r1 = await client.post(
            "/api/v1/copilot/requests",
            headers=headers,
            json={"site_id": "site_123", "page_id": "page_home", "prompt": "Make the hero feel warmer"},
        )
        assert r1.status_code == 200
        assert r1.json()["cache_hit"] is False
        assert mock_llm.calls == calls_before + 1

        r2 = await client.post(
            "/api/v1/copilot/requests",
            headers=headers,
            json={"site_id": "site_123", "page_id": "page_home", "prompt": "Make the hero feel warmer"},
        )
        assert r2.status_code == 200
        assert r2.json()["cache_hit"] is True
        assert mock_llm.calls == calls_before + 1

        usage_resp = await client.get("/api/v1/usage", headers=headers)
        assert usage_resp.status_code == 200
        assert usage_resp.json()["cache_hits"] >= 1
    finally:
        app.dependency_overrides.clear()
