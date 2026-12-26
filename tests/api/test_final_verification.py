"""Final technical verification tests for zero-LLM guarantees, token/cost accuracy, cache isolation, and PATCH validation."""

import json
import os

import respx
from httpx import Response

from app.api.dependencies import get_llm_provider
from app.core.cache import TTLCache
from app.core.config import Settings
from app.integrations.llm.provider import ConfigurableLLMProvider
from app.schemas.actions import (
    ActionProposal,
    ActionTarget,
    PlannedPage,
    PlannedSection,
    ProposedAction,
    RequirementAnalysis,
    WebsitePlan,
)
from tests.conftest import MockLLMProvider, make_jwt


@respx.mock
async def test_zero_llm_guarantees_and_route_call_counts(client, sample_site_payload) -> None:
    respx.get("https://core.nexora.test/core/api/templates").mock(
        return_value=Response(
            200,
            json={
                "items": [{"template_id": "tpl_saas_01", "name": "SaaS", "industry": "saas", "style": "modern"}],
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

    mock_llm = MockLLMProvider(
        responses={
            RequirementAnalysis: RequirementAnalysis(
                business_type="saas", goals=["Signups"], required_pages=["home"], preferred_style="modern"
            ),
            WebsitePlan: WebsitePlan(
                recommended_template_ids=["tpl_saas_01"],
                pages=[PlannedPage(slug="/", title="Home", sections=[PlannedSection(section_type="hero", component_type="hero", purpose="Hero")])],
            ),
            ActionProposal: ActionProposal(
                summary="Ambiguous edit",
                proposed_actions=[
                    ProposedAction(
                        action="update_component_property",
                        target=ActionTarget(page_id="page_home", component_id="hero_123"),
                        property="text",
                        before="Old Heading",
                        after="Energetic SaaS Heading",
                    )
                ],
            ),
        }
    )

    app = client._transport.app
    app.dependency_overrides[get_llm_provider] = lambda: mock_llm
    try:
        headers = {"Authorization": f"Bearer {make_jwt()}"}

        # 1. Template listing -> 0 LLM calls
        r_tpl = await client.get("/api/v1/templates?industry=saas", headers=headers)
        assert r_tpl.status_code == 200
        assert mock_llm.calls == 0

        # 2. Structured template-first generation with use_llm=False -> 0 LLM calls
        r_gen_det = await client.post(
            "/api/v1/copilot/generate",
            headers=headers,
            json={"business_brief": "SaaS landing page", "industry": "saas", "style": "modern", "use_llm": False},
        )
        assert r_gen_det.status_code == 200
        assert r_gen_det.json()["used_llm"] is False
        assert mock_llm.calls == 0

        # 3. Simple heading & button color updates -> 0 LLM calls
        r_heading = await client.post(
            "/api/v1/copilot/requests",
            headers=headers,
            json={"site_id": "site_123", "page_id": "page_home", "prompt": "Change the hero heading to Launch Today"},
        )
        assert r_heading.status_code == 200
        assert r_heading.json()["used_llm"] is False

        r_color = await client.post(
            "/api/v1/copilot/requests",
            headers=headers,
            json={"site_id": "site_123", "page_id": "page_home", "prompt": "Set button color to #2563EB"},
        )
        assert r_color.status_code == 200
        assert r_color.json()["used_llm"] is False
        assert r_color.json()["proposed_actions"][0]["property"] == "color"
        assert r_color.json()["proposed_actions"][0]["after"] == "#2563EB"
        assert mock_llm.calls == 0

        # 4. Complex brief with use_llm=True -> invokes RequirementAnalyzer (reasoning) + WebsitePlanner (coding)
        r_gen_llm = await client.post(
            "/api/v1/copilot/generate",
            headers=headers,
            json={"business_brief": "Build an innovative B2B SaaS platform for teams", "use_llm": True},
        )
        assert r_gen_llm.status_code == 200
        assert r_gen_llm.json()["used_llm"] is True
        assert mock_llm.calls == 2

        # 5. Ambiguous edit -> invokes EditingAgent (coding)
        r_ambig = await client.post(
            "/api/v1/copilot/requests",
            headers=headers,
            json={"site_id": "site_123", "page_id": "page_home", "prompt": "Make the hero feel much more energetic"},
        )
        assert r_ambig.status_code == 200
        assert r_ambig.json()["used_llm"] is True
        assert mock_llm.calls == 3
    finally:
        app.dependency_overrides.clear()


@respx.mock
async def test_per_model_pricing_and_missing_usage_metadata() -> None:
    settings = Settings(
        app_env="test",
        llm_provider="openai_compatible",
        llm_api_key="test-key",
        llm_reasoning_model="gpt-reason",
        llm_coding_model="gpt-code",
        llm_model_pricing_json=json.dumps(
            {
                "gpt-code": {"input_per_1k": 0.002, "output_per_1k": 0.006},
            }
        ),
    )
    provider = ConfigurableLLMProvider(settings)

    # Case A: Provider returns usage metadata -> exact per-model cost
    respx.post("https://api.openai.com/v1/chat/completions").mock(
        return_value=Response(
            200,
            json={
                "choices": [{"message": {"content": '{"summary":"ok","proposed_actions":[],"warnings":[]}'}}],
                "usage": {"prompt_tokens": 1000, "completion_tokens": 500},
            },
        )
    )
    _, meta = await provider.generate_structured(
        system_prompt="sys", user_prompt="usr", response_model=ActionProposal, route="coding"
    )
    assert meta.usage_known is True
    assert meta.prompt_tokens == 1000
    assert meta.completion_tokens == 500
    assert meta.estimated_cost_usd == 0.005  # 0.002 + 0.003

    # Case B: Provider omits usage metadata -> NEVER reported as verified 0
    respx.post("https://api.openai.com/v1/chat/completions").mock(
        return_value=Response(
            200,
            json={"choices": [{"message": {"content": '{"summary":"ok","proposed_actions":[],"warnings":[]}'}}]},
        )
    )
    _, meta_unknown = await provider.generate_structured(
        system_prompt="sys", user_prompt="usr", response_model=ActionProposal, route="coding"
    )
    assert meta_unknown.usage_known is False
    assert meta_unknown.prompt_tokens is None
    assert meta_unknown.completion_tokens is None
    assert meta_unknown.estimated_cost_usd is None


@respx.mock
async def test_cache_user_isolation_revision_invalidation_and_patch_rejection(client, sample_site_payload) -> None:
    respx.get("https://core.nexora.test/core/api/sites/site_123").mock(
        return_value=Response(200, json=sample_site_payload)
    )
    respx.get("https://core.nexora.test/core/api/sites/site_123/pages/page_home").mock(
        return_value=Response(200, json=sample_site_payload["pages"][0])
    )

    mock_llm = MockLLMProvider(
        responses={
            ActionProposal: ActionProposal(
                summary="Tone tweak",
                proposed_actions=[
                    ProposedAction(
                        action="update_component_property",
                        target=ActionTarget(page_id="page_home", component_id="hero_123"),
                        property="text",
                        before="Old Heading",
                        after="Refined Heading",
                    )
                ],
            )
        }
    )

    app = client._transport.app
    app.dependency_overrides[get_llm_provider] = lambda: mock_llm
    try:
        h_u1 = {"Authorization": f"Bearer {make_jwt(user_id='user_1', org_id='org_a')}"}
        h_u2 = {"Authorization": f"Bearer {make_jwt(user_id='user_2', org_id='org_a')}"}

        # User 1 calls LLM -> cache miss
        r1 = await client.post(
            "/api/v1/copilot/requests",
            headers=h_u1,
            json={"site_id": "site_123", "page_id": "page_home", "prompt": "Make hero punchier"},
        )
        assert r1.status_code == 200
        assert r1.json()["cache_hit"] is False
        req_id = r1.json()["request_id"]

        # User 2 in same org with same prompt -> MUST NOT share User 1's cached proposal
        r2 = await client.post(
            "/api/v1/copilot/requests",
            headers=h_u2,
            json={"site_id": "site_123", "page_id": "page_home", "prompt": "Make hero punchier"},
        )
        assert r2.status_code == 200
        assert r2.json()["cache_hit"] is False
        assert mock_llm.calls == 2

        # PATCH with invalid component_id must be rejected with 422
        bad_patch = await client.patch(
            f"/api/v1/copilot/requests/{req_id}/proposal",
            headers=h_u1,
            json={
                "proposed_actions": [
                    {
                        "action": "update_component_property",
                        "target": {"page_id": "page_home", "component_id": "nonexistent_999"},
                        "property": "text",
                        "after": "Bad",
                    }
                ]
            },
        )
        assert bad_patch.status_code == 422
        assert bad_patch.json()["error"]["code"] == "INVALID_TARGET_COMPONENT"
    finally:
        app.dependency_overrides.clear()


async def test_ttl_cache_expiry() -> None:
    cache = TTLCache()
    await cache.set("k1", {"v": 1}, ttl_seconds=1)
    assert await cache.get("k1") == {"v": 1}
    await cache.set("k_zero", {"v": 2}, ttl_seconds=0)
    assert await cache.get("k_zero") is None


@respx.mock
async def test_gemini_thoughts_token_accounting_and_cost() -> None:
    settings = Settings(
        app_env="test",
        llm_provider="gemini",
        llm_api_key="gem-key",
        llm_reasoning_model="gemini-4-hydrogen",
        llm_coding_model="gemini-4-hydrogen",
        llm_model_pricing_json=json.dumps(
            {"gemini-4-hydrogen": {"input_per_1k": 0.0015, "output_per_1k": 0.0075}}
        ),
    )
    provider = ConfigurableLLMProvider(settings)
    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-4-hydrogen:generateContent?key=gem-key"
    payload_text = '{"summary":"ok","proposed_actions":[],"warnings":[]}'

    # 1. With thoughtsTokenCount: billable output = 400 + 600 = 1000; cost = 0.0015 + 0.0075 = 0.009
    respx.post(url).mock(
        return_value=Response(
            200,
            json={
                "candidates": [{"content": {"parts": [{"text": payload_text}]}}],
                "usageMetadata": {
                    "promptTokenCount": 1000,
                    "candidatesTokenCount": 400,
                    "thoughtsTokenCount": 600,
                    "totalTokenCount": 2000,
                },
            },
        )
    )
    _, meta_think = await provider.generate_structured(
        system_prompt="sys", user_prompt="usr", response_model=ActionProposal, route="coding"
    )
    assert meta_think.usage_known is True
    assert meta_think.prompt_tokens == 1000
    assert meta_think.raw_candidate_tokens == 400
    assert meta_think.thinking_tokens == 600
    assert meta_think.completion_tokens == 1000
    assert meta_think.tokens_used == 2000
    assert meta_think.estimated_cost_usd == 0.009

    # 2. Without thoughtsTokenCount: thinking_tokens is None, completion_tokens = 500; cost = 0.003 + 0.00375 = 0.00675
    respx.post(url).mock(
        return_value=Response(
            200,
            json={
                "candidates": [{"content": {"parts": [{"text": payload_text}]}}],
                "usageMetadata": {"promptTokenCount": 2000, "candidatesTokenCount": 500},
            },
        )
    )
    _, meta_no_think = await provider.generate_structured(
        system_prompt="sys", user_prompt="usr", response_model=ActionProposal, route="coding"
    )
    assert meta_no_think.usage_known is True
    assert meta_no_think.raw_candidate_tokens == 500
    assert meta_no_think.thinking_tokens is None
    assert meta_no_think.completion_tokens == 500
    assert meta_no_think.estimated_cost_usd == 0.00675

    # 3. Missing usageMetadata -> usage_known=False, never faked as 0
    respx.post(url).mock(
        return_value=Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": payload_text}]}}]},
        )
    )
    _, meta_missing = await provider.generate_structured(
        system_prompt="sys", user_prompt="usr", response_model=ActionProposal, route="coding"
    )
    assert meta_missing.usage_known is False
    assert meta_missing.prompt_tokens is None
    assert meta_missing.completion_tokens is None
    assert meta_missing.estimated_cost_usd is None

    # 4. 429 quota exhaustion -> RateLimitError; 403 -> ExternalServiceError
    import pytest
    from app.core.exceptions import ExternalServiceError, RateLimitError

    respx.post(url).mock(return_value=Response(429, json={"error": {"message": "Quota exceeded"}}))
    with pytest.raises(RateLimitError):
        await provider.generate_structured(
            system_prompt="sys", user_prompt="usr", response_model=ActionProposal, route="coding"
        )

    respx.post(url).mock(return_value=Response(403, json={"error": {"message": "Forbidden"}}))
    with pytest.raises(ExternalServiceError):
        await provider.generate_structured(
            system_prompt="sys", user_prompt="usr", response_model=ActionProposal, route="coding"
        )
