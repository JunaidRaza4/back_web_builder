"""Deterministic request classifier to avoid unnecessary LLM calls."""

import re
from enum import StrEnum


class TaskIntent(StrEnum):
    TEMPLATE_DISCOVERY = "template_discovery"
    DETERMINISTIC_EDIT = "deterministic_edit"
    LLM_EDIT = "llm_edit"
    CONTENT_GENERATION = "content_generation"
    WEBSITE_PLANNING = "website_planning"
    IMAGE_REQUEST = "image_request"


_TEMPLATE_RE = re.compile(
    r"(?:\b(?:find|search|show|list|recommend)\b.*\b(?:template|templates|theme|themes|layout)\b"
    r"|\b(?:template|templates|theme|themes|layout)\b.*\b(?:find|search|show|list|recommend)\b)",
    re.IGNORECASE,
)
_IMAGE_RE = re.compile(r"\b(generate|create|find|search)\b.*\b(image|photo|illustration|picture|banner)\b", re.IGNORECASE)
_PLAN_RE = re.compile(r"\b(plan|structure|blueprint|create\s+a\s+website|build\s+a\s+site|business\s+brief)\b", re.IGNORECASE)
_CONTENT_RE = re.compile(r"\b(write|generate|rewrite|draft)\b.*\b(copy|description|bio|about|seo|blog|article)\b", re.IGNORECASE)


def classify_prompt(prompt: str, *, has_deterministic_match: bool) -> TaskIntent:
    """Classify user prompt deterministically before routing to agents."""
    if has_deterministic_match:
        return TaskIntent.DETERMINISTIC_EDIT
    text = prompt.strip()
    if _TEMPLATE_RE.search(text):
        return TaskIntent.TEMPLATE_DISCOVERY
    if _IMAGE_RE.search(text):
        return TaskIntent.IMAGE_REQUEST
    if _PLAN_RE.search(text):
        return TaskIntent.WEBSITE_PLANNING
    if _CONTENT_RE.search(text):
        return TaskIntent.CONTENT_GENERATION
    return TaskIntent.LLM_EDIT
