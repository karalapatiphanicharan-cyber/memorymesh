"""Deterministic text and attribute rules used by memory matching.

No embeddings are used in Phase 5. The helpers here are intentionally small,
transparent and unit-testable: token overlap, attribute cardinality and the
explicit change cues that justify closing an old interval.
"""

from __future__ import annotations

import re

from app.extraction.normalizer import (
    attribute_key,
    canonical_attribute,
    collapse_whitespace,
)

_TOKEN = re.compile(r"[a-z0-9+#.]+")
_SOURCE_NOTE = re.compile(r"\s+—\s+Source\s*\(", re.IGNORECASE)
_ARTICLES = {"a", "an", "the"}

#: Attributes that can hold several values at the same time.
MULTI_VALUED_ATTRIBUTES: frozenset[str] = frozenset(
    {
        "programming language",
        "learning framework",
        "framework",
        "skill",
        "interest",
        "hobby",
        "technology",
        "project",
        "current project",
        "preference",
    }
)

#: Attributes for which one current value is expected per context.
FUNCTIONAL_ATTRIBUTES: frozenset[str] = frozenset(
    {
        "education",
        "institution",
        "employer",
        "job title",
        "location",
        "ui preference",
        "career goal",
        "goal",
        "name",
        "age",
    }
)

_STOP_CUES = (
    "stopped",
    "quit",
    "no longer",
    "not anymore",
    "used to",
    "previously",
    "formerly",
    "gave up",
)
_CHANGE_CUES = (
    "moved",
    "switched",
    "changed",
    "actually",
    "i meant",
    "correction",
)
_PRESENT_CUES = ("now", "currently", "these days", "at the moment")
_NEGATION_CUES = ("not", "never", "no longer", "don't", "do not", "stopped", "anymore")


def normalized(value: str) -> str:
    """Lowercase, punctuation-normalized text used for comparisons."""
    return " ".join(t for t in _TOKEN.findall(value.casefold()) if t not in _ARTICLES)


def tokens(value: str) -> set[str]:
    return set(normalized(value).split())


def attribute_name(attribute: str) -> str:
    return attribute_key(canonical_attribute(attribute))


def cardinality(attribute: str) -> str:
    """Return ``multi``, ``functional`` or ``unknown`` for an attribute."""
    key = attribute_name(attribute)
    if key in MULTI_VALUED_ATTRIBUTES:
        return "multi"
    if key in FUNCTIONAL_ATTRIBUTES:
        return "functional"
    return "unknown"


def value_similarity(left: str, right: str) -> float:
    if not left.strip() or not right.strip():
        return 0.0
    if normalized(left) == normalized(right):
        return 1.0
    left_tokens, right_tokens = tokens(left), tokens(right)
    if not left_tokens or not right_tokens:
        return 0.0
    overlap = len(left_tokens & right_tokens)
    return round(overlap / len(left_tokens | right_tokens), 4)


def context_base(context: str) -> str:
    """Drop the Phase 4 source note before comparing context tags."""
    return collapse_whitespace(_SOURCE_NOTE.split(context or "", maxsplit=1)[0])


def contexts_compatible(left: str, right: str) -> bool:
    left_base, right_base = context_base(left), context_base(right)
    if not left_base or not right_base:
        return True
    if normalized(left_base) == normalized(right_base):
        return True
    return value_similarity(left_base, right_base) >= 0.5


def source_mentions(source: str, value: str) -> bool:
    """True when a value (or all of its meaningful tokens) occurs in the source."""
    source_norm = normalized(source)
    value_norm = normalized(value)
    if not value_norm:
        return False
    if value_norm in source_norm:
        return True
    value_tokens = [t for t in value_norm.split() if len(t) > 1 or t.isdigit()]
    if not value_tokens:
        return False
    return all(token in set(source_norm.split()) for token in value_tokens)


def is_refinement(old_value: str, new_value: str) -> bool:
    """True when the new value keeps the old meaning and adds detail."""
    old_tokens, new_tokens = tokens(old_value), tokens(new_value)
    if not old_tokens or len(new_tokens) <= len(old_tokens):
        return False
    if old_tokens <= new_tokens:
        return True
    old_norm, new_norm = normalized(old_value), normalized(new_value)
    return bool(old_norm) and len(old_norm) >= 3 and old_norm in new_norm


def text_cues(text: str) -> dict[str, bool]:
    lowered = (text or "").casefold()
    return {
        "stop": any(cue in lowered for cue in _STOP_CUES),
        "change": any(cue in lowered for cue in _CHANGE_CUES),
        "present": any(cue in lowered for cue in _PRESENT_CUES),
        "negation": any(cue in lowered for cue in _NEGATION_CUES),
    }


def explicit_transition(text: str, old_value: str, attribute: str) -> bool:
    """Whether the text explicitly changes the old value.

    A mere ``started learning Java`` does not close an existing Python skill:
    the source must contain a stop/change cue and either mention the old value
    or use a functional attribute. ``now`` alone is not enough for a
    multi-valued attribute.
    """
    cues = text_cues(text)
    multi = cardinality(attribute) == "multi"
    mentions_old = source_mentions(text, old_value)
    if cues["stop"]:
        return mentions_old or not multi
    if cues["change"]:
        return mentions_old or not multi
    if cues["present"] and not multi:
        return True
    return False


def has_negation(text: str) -> bool:
    return text_cues(text)["negation"]
