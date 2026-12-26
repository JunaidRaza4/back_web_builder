"""Mandatory ActionProposal validator against verified Nexora page/component context."""

from typing import Any

from app.core.exceptions import ValidationFailedError
from app.schemas.actions import ALLOWED_ACTIONS, ActionProposal
from app.validators.schema_validator import validate_safe_value

# Default MVP allow-listed properties when Core Component Schema API does not specify
DEFAULT_ALLOWED_PROPERTIES = frozenset(
    {"text", "heading", "subheading", "label", "href", "alt", "color", "background_color"}
)


def _index_components(page_data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Flatten page component tree into {component_id: component_dict}."""
    index: dict[str, dict[str, Any]] = {}

    def _walk(node: Any) -> None:
        if isinstance(node, dict):
            comp_id = node.get("id") or node.get("component_id")
            if comp_id:
                index[str(comp_id)] = node
            for child in node.get("children", []) or []:
                _walk(child)
        elif isinstance(node, list):
            for item in node:
                _walk(item)

    _walk(page_data.get("components") or page_data.get("component_tree") or [])
    return index


def validate_action_proposal(
    *,
    proposal: ActionProposal,
    pages_by_id: dict[str, dict[str, Any]],
    component_schemas: dict[str, Any] | None = None,
) -> ActionProposal:
    """Validate every proposed action against verified Nexora pages, components, and schemas."""
    if not proposal.proposed_actions:
        raise ValidationFailedError("Proposal contains no executable actions.", code="EMPTY_PROPOSAL")

    for act in proposal.proposed_actions:
        if act.action not in ALLOWED_ACTIONS:
            raise ValidationFailedError(
                f"Action '{act.action}' is not in the allow-list.",
                code="INVALID_ACTION",
            )

        page_data = pages_by_id.get(act.target.page_id)
        if page_data is None:
            raise ValidationFailedError(
                f"Target page '{act.target.page_id}' does not exist in this site.",
                code="INVALID_TARGET_PAGE",
            )

        comp_index = _index_components(page_data)
        component = comp_index.get(act.target.component_id)
        if component is None:
            raise ValidationFailedError(
                f"Target component '{act.target.component_id}' not found on page '{act.target.page_id}'.",
                code="INVALID_TARGET_COMPONENT",
            )

        comp_type = str(component.get("type") or "")
        allowed_props = DEFAULT_ALLOWED_PROPERTIES
        if component_schemas and comp_type in component_schemas:
            schema_props = component_schemas[comp_type].get("allowed_properties")
            if isinstance(schema_props, (list, set, tuple)):
                allowed_props = frozenset(schema_props)

        if act.property not in allowed_props:
            raise ValidationFailedError(
                f"Property '{act.property}' is not supported for component type '{comp_type}'.",
                code="INVALID_ACTION",
            )

        validate_safe_value(act.property, act.after)

    return proposal
