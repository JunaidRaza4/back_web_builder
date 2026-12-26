"""Content safety and value constraints validator."""

import re
from typing import Any

from app.core.exceptions import ValidationFailedError

DANGEROUS_PATTERNS = [
    re.compile(r"<\s*script\b", re.IGNORECASE),
    re.compile(r"javascript\s*:", re.IGNORECASE),
    re.compile(r"\bon(?:error|load|click|mouseover|focus)\s*=", re.IGNORECASE),
    re.compile(r"<\s*iframe\b", re.IGNORECASE),
    re.compile(r"\b(?:DROP\s+TABLE|DELETE\s+FROM|UNION\s+SELECT)\b", re.IGNORECASE),
    re.compile(r"\$\([^)]+\)"),
]

MAX_TEXT_LENGTH = 2000


_COLOR_RE = re.compile(r"^(?:#[0-9a-fA-F]{3,8}|[a-zA-Z]{3,20})$")


def validate_safe_value(prop_name: str, value: Any) -> None:
    """Reject executable HTML, arbitrary JS, SQL, shell commands, and oversized payloads."""
    if not isinstance(value, str):
        raise ValidationFailedError(
            f"Property '{prop_name}' must be a string value.",
            code="INVALID_PROPERTY_TYPE",
        )

    if len(value) > MAX_TEXT_LENGTH:
        raise ValidationFailedError(
            f"Property '{prop_name}' exceeds maximum length of {MAX_TEXT_LENGTH} characters.",
            code="VALUE_TOO_LONG",
        )

    for pattern in DANGEROUS_PATTERNS:
        if pattern.search(value):
            raise ValidationFailedError(
                f"Unsafe content detected in property '{prop_name}'.",
                code="UNSAFE_CONTENT",
            )

    if prop_name in ("color", "background_color") and not _COLOR_RE.match(value.strip()):
        raise ValidationFailedError(
            f"Color property '{prop_name}' must be a valid hex color (#RGB/#RRGGBB) or CSS color name.",
            code="INVALID_COLOR",
        )

    if prop_name in ("href", "url", "src"):
        lowered = value.strip().lower()
        if not (
            lowered.startswith("https://")
            or lowered.startswith("http://")
            or lowered.startswith("/")
        ):
            raise ValidationFailedError(
                f"URL property '{prop_name}' must use https://, http://, or a relative '/' path.",
                code="INVALID_URL",
            )
