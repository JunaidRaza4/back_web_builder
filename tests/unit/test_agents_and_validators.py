"""Unit tests for classifier, agents, and mandatory validators."""

import pytest

from app.agents.content_agent import ContentAgent, _GeneratedCopy
from app.agents.editing_agent import DeterministicEditingService, EditingAgent
from app.agents.requirement_analyzer import RequirementAnalyzer
from app.agents.website_planner import WebsitePlanner
from app.core.exceptions import ValidationFailedError
from app.orchestrator.classifier import TaskIntent, classify_prompt
from app.schemas.actions import (
    ActionProposal,
    ActionTarget,
    PlannedPage,
    PlannedSection,
    ProposedAction,
    RequirementAnalysis,
    WebsitePlan,
)
from app.validators.action_validator import validate_action_proposal
from tests.conftest import MockLLMProvider


def test_classifier_routing() -> None:
    assert classify_prompt("Change the hero heading to Hi", has_deterministic_match=True) == TaskIntent.DETERMINISTIC_EDIT
    assert classify_prompt("Find templates for a SaaS landing page", has_deterministic_match=False) == TaskIntent.TEMPLATE_DISCOVERY
    assert classify_prompt("Generate a banner image for hero", has_deterministic_match=False) == TaskIntent.IMAGE_REQUEST
    assert classify_prompt("Plan a website structure for my bakery", has_deterministic_match=False) == TaskIntent.WEBSITE_PLANNING
    assert classify_prompt("Write a product description for our coffee", has_deterministic_match=False) == TaskIntent.CONTENT_GENERATION
    assert classify_prompt("Make the hero feel warmer", has_deterministic_match=False) == TaskIntent.LLM_EDIT


def test_deterministic_editing_bypasses_llm(sample_site_payload) -> None:
    pages = {"page_home": sample_site_payload["pages"][0]}
    svc = DeterministicEditingService()
    proposal = svc.try_build_proposal(
        prompt="Change the hero heading to Welcome to Nexora",
        pages_by_id=pages,
        preferred_page_id="page_home",
    )
    assert proposal is not None
    assert len(proposal.proposed_actions) == 1
    act = proposal.proposed_actions[0]
    assert act.target.component_id == "hero_123"
    assert act.property == "text"
    assert act.before == "Old Heading"
    assert act.after == "Welcome to Nexora"


async def test_requirement_analyzer_and_website_planner_structured_outputs() -> None:
    analysis = RequirementAnalysis(
        business_type="Bakery",
        goals=["Online orders"],
        target_audience="Local customers",
        required_pages=["home", "menu"],
        preferred_style="warm",
        language="en",
    )
    plan = WebsitePlan(
        recommended_template_ids=["tpl_bakery_01"],
        pages=[
            PlannedPage(
                slug="/",
                title="Home",
                sections=[
                    PlannedSection(
                        section_type="hero",
                        component_type="hero",
                        purpose="Main headline",
                        suggested_props={"text": "Fresh Bread Daily"},
                    )
                ],
            )
        ],
    )
    mock_llm = MockLLMProvider(responses={RequirementAnalysis: analysis, WebsitePlan: plan})

    out_analysis, _ = await RequirementAnalyzer(mock_llm).analyze(prompt="Build a bakery website")
    assert out_analysis.business_type == "Bakery"

    out_plan, _ = await WebsitePlanner(mock_llm).plan(
        analysis=out_analysis,
        available_component_types=["hero", "button"],
        candidate_template_ids=["tpl_bakery_01"],
    )
    assert out_plan.recommended_template_ids == ["tpl_bakery_01"]
    assert out_plan.pages[0].sections[0].component_type == "hero"


async def test_content_agent_and_editing_agent_structured_outputs(sample_site_payload) -> None:
    copy_out = _GeneratedCopy(generated_text="Artisan Coffee, Roasted Daily", alternatives=[])
    edit_out = ActionProposal(
        summary="Update hero text",
        proposed_actions=[
            ProposedAction(
                action="update_component_property",
                target=ActionTarget(page_id="page_home", component_id="hero_123"),
                property="text",
                before="Old Heading",
                after="Artisan Coffee",
            )
        ],
    )
    mock_llm = MockLLMProvider(responses={_GeneratedCopy: copy_out, ActionProposal: edit_out})

    copy_res, _ = await ContentAgent(mock_llm).generate_copy(
        content_type="heading", instruction="Write coffee hero", tone="warm", locale="en"
    )
    assert copy_res.generated_text == "Artisan Coffee, Roasted Daily"

    pages = {"page_home": sample_site_payload["pages"][0]}
    edit_res, _ = await EditingAgent(mock_llm).propose_edit(
        prompt="Make hero about coffee", pages_by_id=pages, preferred_page_id="page_home"
    )
    assert edit_res.proposed_actions[0].after == "Artisan Coffee"


def test_validator_rejects_unsupported_property_and_unsafe_content(sample_site_payload) -> None:
    pages = {"page_home": sample_site_payload["pages"][0]}

    bad_prop = ActionProposal(
        summary="Bad prop",
        proposed_actions=[
            ProposedAction(
                action="update_component_property",
                target=ActionTarget(page_id="page_home", component_id="hero_123"),
                property="custom_js_eval",
                after="alert(1)",
            )
        ],
    )
    with pytest.raises(ValidationFailedError) as exc_info:
        validate_action_proposal(proposal=bad_prop, pages_by_id=pages)
    assert exc_info.value.code == "INVALID_ACTION"

    xss_prop = ActionProposal(
        summary="XSS attempt",
        proposed_actions=[
            ProposedAction(
                action="update_component_property",
                target=ActionTarget(page_id="page_home", component_id="hero_123"),
                property="text",
                after="<script>alert('xss')</script>",
            )
        ],
    )
    with pytest.raises(ValidationFailedError) as exc_xss:
        validate_action_proposal(proposal=xss_prop, pages_by_id=pages)
    assert exc_xss.value.code == "UNSAFE_CONTENT"

    bad_url = ActionProposal(
        summary="Bad URL",
        proposed_actions=[
            ProposedAction(
                action="update_component_property",
                target=ActionTarget(page_id="page_home", component_id="cta_01"),
                property="href",
                after="javascript:alert(1)",
            )
        ],
    )
    with pytest.raises(ValidationFailedError):
        validate_action_proposal(proposal=bad_url, pages_by_id=pages)
