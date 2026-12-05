"""Construct the text that is embedded for a memory.

Only fields that already exist on the memory document are used. The text is
stable and human-readable so retrieval behaviour stays explainable:

``Subject: User. Category: Education. Attribute: University. Value: Gitam
University. Context: Undergraduate education.``
"""

from __future__ import annotations

import hashlib
import re
from typing import Any, Mapping

#: Bump when the embedded text format changes so hashes invalidate naturally.
TEXT_VERSION = "v1"

_FIELDS: tuple[tuple[str, str], ...] = (
    ("subject", "Subject"),
    ("category", "Category"),
    ("attribute", "Attribute"),
    ("value", "Value"),
    ("context", "Context"),
)


def _clean(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    return re.sub(r"\s+", " ", text)


def build_memory_text(memory: Mapping[str, Any]) -> str:
    """Build the deterministic embedding input for a stored memory."""
    parts = [
        f"{label}: {_clean(memory.get(field))}."
        for field, label in _FIELDS
        if _clean(memory.get(field))
    ]
    return " ".join(parts)


def build_candidate_text(candidate: Mapping[str, Any]) -> str:
    """Same shape as a memory, used only for previews and tests."""
    return build_memory_text(candidate)


def content_hash(text: str) -> str:
    """Content fingerprint including the text-format version."""
    payload = f"{TEXT_VERSION}\n{text}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()
