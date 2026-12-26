"""Editing Agent & Deterministic Editing Service."""

import json
import re
from typing import Any

from app.core.exceptions import ValidationFailedError
from app.integrations.llm.base import LLMProvider, LLMResult
from app.orchestrator.context_optimizer import prune_pages_context
from app.schemas.actions import ActionProposal, ActionTarget, ProposedAction
from app.validators.action_validator import _index_components

# Matches explicit instructions like:
# "Change the hero heading to Welcome to Nexora"
# "Update hero text to 'Build Faster'"
# "Set cta label to Get Started"
_EXPLICIT_EDIT_RE = re.compile(
    r"^(?:change|update|set|replace)\s+(?:the\s+)?"
    r"(?P<target_hint>[a-zA-Z0-9_\-\s]{1,40}?)\s+"
    r"(?P<prop>heading|subheading|text|label|href|alt|color|background_color)\s+"
    r"(?:to|with|as)\s+['\"]?(?P<value>.+?)['\"]?$",
    re.IGNORECASE,
)


def _find_component(
    *,
    pages_by_id: dict[str, dict[str, Any]],
    preferred_page_id: str | None,
    preferred_component_id: str | None,
    target_hint: str,
) -> tuple[str, dict[str, Any]] | None:
    """Resolve a component deterministically from verified Nexora page context."""
    page_ids = [preferred_page_id] if preferred_page_id and preferred_page_id in pages_by_id else list(pages_by_id.keys())
    hint = target_hint.strip().lower()

    for pid in page_ids:
        comp_index = _index_components(pages_by_id[pid])
        if preferred_component_id and preferred_component_id in comp_index:
            return pid, comp_index[preferred_component_id]

        for cid, comp in comp_index.items():
            comp_type = str(comp.get("type") or "").lower()
            comp_role = str(comp.get("role") or comp.get("name") or "").lower()
            if hint in cid.lower() or hint in comp_type or (comp_role and hint in comp_role):
                return pid, comp

    return None


class DeterministicEditingService:
    """Handles clear, explicit property updates WITHOUT calling an LLM."""

    def try_build_proposal(
        self,
        *,
        prompt: str,
        pages_by_id: dict[str, dict[str, Any]],
        preferred_page_id: str | None = None,
        preferred_component_id: str | None = None,
    ) -> ActionProposal | None:
        match = _EXPLICIT_EDIT_RE.match(prompt.strip())
        if not match:
            return None

        target_hint = match.group("target_hint")
        prop_name = match.group("prop").lower()
        new_value = match.group("value").strip()

        resolved = _find_component(
            pages_by_id=pages_by_id,
            preferred_page_id=preferred_page_id,
            preferred_component_id=preferred_component_id,
            target_hint=target_hint,
        )
        if resolved is None:
            return None

        page_id, component = resolved
        component_id = str(component.get("id") or component.get("component_id"))
        props = component.get("props") if isinstance(component.get("props"), dict) else component

        # Map 'heading' -> 'text' if component stores primary text under 'text' and has no 'heading'
        actual_prop = prop_name
        if prop_name not in props and prop_name == "heading" and "text" in props:
            actual_prop = "text"

        before_val = props.get(actual_prop)

        return ActionProposal(
            summary=f"Update {target_hint.strip()} {actual_prop}",
            proposed_actions=[
                ProposedAction(
                    action="update_component_property",
                    target=ActionTarget(page_id=page_id, component_id=component_id),
                    property=actual_prop,
                    before=before_val,
                    after=new_value,
                )
            ],
            warnings=[],
        )


class EditingAgent:
    """LLM-assisted editor for ambiguous natural-language Copilot instructions."""

    def __init__(self, llm: LLMProvider) -> None:
        self.llm = llm

    async def propose_edit(
        self,
        *,
        prompt: str,
        pages_by_id: dict[str, dict[str, Any]],
        preferred_page_id: str | None = None,
        preferred_component_id: str | None = None,
        locale: str = "en",
        max_context_chars: int = 12000,
    ) -> tuple[ActionProposal, LLMResult]:
        if not pages_by_id:
            raise ValidationFailedError("No page context available for editing.", code="MISSING_CONTEXT")

        relevant_pages = prune_pages_context(
            pages_by_id,
            preferred_page_id=preferred_page_id,
            preferred_component_id=preferred_component_id,
            max_chars=max_context_chars,
        )

        system_prompt = (
            "You are the Nexora Website Editing Agent. Translate the user's instruction into "
            "structured 'update_component_property' actions using ONLY the exact page_id, "
            "component_id, and existing property names from the provided page context. "
            "Never invent component IDs or unsupported properties."
        )
        user_payload = {
            "locale": locale,
            "instruction": prompt,
            "pages": relevant_pages,
        }
        return await self.llm.generate_structured(
            system_prompt=system_prompt,
            user_prompt=json.dumps(user_payload),
            response_model=ActionProposal,
            route="coding",
        )
