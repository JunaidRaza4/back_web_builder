"""Token optimization: deterministic context pruning before hosted LLM calls."""

import json
from typing import Any


def prune_pages_context(
    pages_by_id: dict[str, dict[str, Any]],
    *,
    preferred_page_id: str | None = None,
    preferred_component_id: str | None = None,
    max_chars: int = 12000,
) -> dict[str, dict[str, Any]]:
    """Trim irrelevant pages and oversized non-editable fields to minimize token usage."""
    target_pages = (
        {preferred_page_id: pages_by_id[preferred_page_id]}
        if preferred_page_id and preferred_page_id in pages_by_id
        else pages_by_id
    )

    pruned: dict[str, dict[str, Any]] = {}
    for pid, page in target_pages.items():
        components = page.get("components") or page.get("component_tree") or []
        if preferred_component_id and isinstance(components, list):
            matched = [
                c
                for c in components
                if isinstance(c, dict) and (c.get("id") or c.get("component_id")) == preferred_component_id
            ]
            if matched:
                components = matched
        pruned[pid] = {
            "id": page.get("id") or page.get("page_id") or pid,
            "title": page.get("title", ""),
            "components": components,
        }

    if len(json.dumps(pruned)) <= max_chars:
        return pruned

    for page in pruned.values():
        for comp in page.get("components", []):
            if isinstance(comp, dict):
                comp.pop("styles", None)
                comp.pop("metadata", None)
    return pruned

