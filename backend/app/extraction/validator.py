"""Candidate validation.

Raw model output is never trusted. Every candidate is rebuilt through these
checks before it is stored or returned, and approval re-validates reviewer
edits with the same rules.
"""

from __future__ import annotations

from datetime import datetime

from app.extraction.categorizer import categorize, coerce_category
from app.extraction.normalizer import (
    canonical_attribute,
    normalize_source_text,
    normalize_subject,
    normalize_value,
)
from app.models.memory import MemoryCategory


class CandidateValidationError(ValueError):
    """Raised when a candidate cannot be represented safely."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("; ".join(errors))


def validate_candidate(
    *,
    subject: str,
    attribute: str,
    value: str,
    category: str | MemoryCategory | None,
    confidence: float,
    temporal: dict | None,
    source_text: str,
    source_type: str = "user_input",
    context: str = "",
) -> dict:
    """Normalize and validate one candidate; raise ``CandidateValidationError``."""
    errors: list[str] = []

    normalized_subject = normalize_subject(subject)
    normalized_attribute = canonical_attribute(attribute)
    normalized_value = normalize_value(value)
    normalized_source = normalize_source_text(source_text)

    if not normalized_subject:
        errors.append("subject must not be empty")
    elif len(normalized_subject) > 120:
        errors.append("subject must be 120 characters or fewer")

    if not normalized_attribute:
        errors.append("attribute must not be empty")
    elif len(normalized_attribute) > 120:
        errors.append("attribute must be 120 characters or fewer")

    if not normalized_value:
        errors.append("value must not be empty")
    elif len(normalized_value) > 2000:
        errors.append("value must be 2000 characters or fewer")

    if not normalized_source:
        errors.append("source_text must be retained")

    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
        errors.append("confidence must be a number")
        score = 0.0
    else:
        score = float(confidence)
        if not 0.0 <= score <= 1.0:
            errors.append("confidence must be between 0 and 1")

    resolved_category = coerce_category(
        category.value if isinstance(category, MemoryCategory) else category
    )
    if resolved_category is None:
        # An unusable hint becomes Other; it is not silently invented.
        resolved_category = categorize(
            normalized_attribute,
            normalized_value,
            str(category) if category else None,
        )
        if resolved_category is MemoryCategory.OTHER and category:
            errors.append(f"unknown category: {category}")

    temporal = temporal or {}
    valid_from = temporal.get("valid_from")
    valid_to = temporal.get("valid_to")
    expression = temporal.get("temporal_expression")

    for label, moment in (("valid_from", valid_from), ("valid_to", valid_to)):
        if moment is not None and not isinstance(moment, datetime):
            errors.append(f"{label} must be an ISO-8601 timestamp")
    if isinstance(valid_from, datetime) and isinstance(valid_to, datetime):
        if valid_to < valid_from:
            errors.append("valid_to must not precede valid_from")

    if expression is not None:
        expression = str(expression).strip()[:200] or None

    if errors:
        raise CandidateValidationError(errors)

    return {
        "subject": normalized_subject,
        "attribute": normalized_attribute,
        "value": normalized_value,
        "category": resolved_category.value,
        "context": (context or "").strip()[:2000],
        "source_text": normalized_source,
        "source_type": source_type,
        "confidence": round(score, 2),
        "temporal": {
            "valid_from": valid_from,
            "valid_to": valid_to,
            "temporal_expression": expression,
        },
    }
