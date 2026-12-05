"""Normalization of extracted values.

Everything that reaches MongoDB passes through this module: whitespace is
collapsed, leading articles are removed, known attribute synonyms map to one
canonical display name, and the grounding check proves that a value actually
appears in the source text (the anti-hallucination guard).
"""

from __future__ import annotations

import re

_WHITESPACE = re.compile(r"\s+")
_LEADING_ARTICLE = re.compile(r"^(?:a|an|the)\s+", re.IGNORECASE)
_TRAILING_PUNCTUATION = ".,;:!?\"'`"
_TOKEN = re.compile(r"[a-z0-9+#.]+")

#: Attribute synonyms -> canonical display name. Keys are normalized with
#: ``attribute_key`` (lowercase, punctuation collapsed to spaces).
ATTRIBUTE_ALIASES: dict[str, str] = {
    "programming language": "Programming Language",
    "programming languages": "Programming Language",
    "language": "Programming Language",
    "languages": "Programming Language",
    "coding language": "Programming Language",
    "learning framework": "Learning Framework",
    "framework being learned": "Learning Framework",
    "framework": "Framework",
    "skill": "Skill",
    "skills": "Skill",
    "technical skill": "Skill",
    "education": "Education",
    "academic qualification": "Education",
    "qualification": "Education",
    "degree": "Education",
    "institution": "Institution",
    "university": "Institution",
    "college": "Institution",
    "employer": "Employer",
    "company": "Employer",
    "organization": "Employer",
    "organisation": "Employer",
    "workplace": "Employer",
    "job title": "Job Title",
    "role": "Job Title",
    "position": "Job Title",
    "designation": "Job Title",
    "location": "Location",
    "city": "Location",
    "country": "Location",
    "residence": "Location",
    "place of residence": "Location",
    "ui preference": "UI Preference",
    "theme preference": "UI Preference",
    "interface preference": "UI Preference",
    "preference": "Preference",
    "preferences": "Preference",
    "career goal": "Career Goal",
    "career aspiration": "Career Goal",
    "goal": "Goal",
    "goals": "Goal",
    "current project": "Current Project",
    "project": "Project",
    "project name": "Project",
    "side project": "Project",
    "interest": "Interest",
    "interests": "Interest",
    "hobby": "Interest",
    "hobbies": "Interest",
    "technology": "Technology",
    "tool": "Technology",
    "tools": "Technology",
    "tech stack": "Technology",
    "name": "Name",
    "full name": "Name",
    "age": "Age",
}


def collapse_whitespace(value: str) -> str:
    return _WHITESPACE.sub(" ", value).strip()


def attribute_key(value: str) -> str:
    """Lowercase key used for synonym lookup (``Programming_Language`` -> ...)."""
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def canonical_attribute(value: str) -> str:
    """Return the canonical display attribute, e.g. ``programming_language``.

    ``Programming Language``. Unknown attributes are title-cased rather than
    dropped, because a reviewer may still recognise them.
    """
    cleaned = collapse_whitespace(value.replace("_", " "))
    if not cleaned:
        return ""
    alias = ATTRIBUTE_ALIASES.get(attribute_key(cleaned))
    if alias:
        return alias
    return " ".join(part[:1].upper() + part[1:] for part in cleaned.split(" "))


def normalize_subject(value: str) -> str:
    cleaned = collapse_whitespace(value)
    if not cleaned:
        # An explicit empty subject is a validation error; callers that mean
        # the demo user pass "User" or "I" explicitly.
        return ""
    lowered = cleaned.lower().rstrip(".")
    if lowered in {"i", "me", "my", "myself", "user", "the user"}:
        return "User"
    return cleaned


def normalize_value(value: str) -> str:
    """Trim punctuation/articles and capitalize an ordinary lowercase value.

    Candidate values keep their original meaning; only presentation is
    normalized. ``iPhone`` and ``eBay`` keep their casing.
    """
    cleaned = collapse_whitespace(value).strip(_TRAILING_PUNCTUATION)
    cleaned = _LEADING_ARTICLE.sub("", cleaned).strip()
    cleaned = collapse_whitespace(cleaned).strip(_TRAILING_PUNCTUATION)
    if cleaned and cleaned[0].islower() and not (
        len(cleaned) > 1 and cleaned[1].isupper()
    ):
        cleaned = cleaned[0].upper() + cleaned[1:]
    return cleaned


def normalize_source_text(value: str, limit: int = 1000) -> str:
    cleaned = collapse_whitespace(value)
    if len(cleaned) > limit:
        cleaned = f"{cleaned[: limit - 1].rstrip()}…"
    return cleaned


def split_values(value: str) -> list[str]:
    """Split ``Python and Java`` / ``Java, Python`` into separate values.

    Only list separators surrounded by whitespace or commas are used, so
    ``R&D`` and ``C++`` stay intact.
    """
    parts = re.split(r"\s*,\s*|\s*;\s*|\s+(?:and|&)\s+", value)
    result: list[str] = []
    seen: set[str] = set()
    for part in parts:
        cleaned = part.strip()
        if not cleaned or cleaned.lower() in {"etc", "etc.", "and"}:
            continue
        key = cleaned.casefold()
        if key in seen:
            continue
        seen.add(key)
        result.append(cleaned)
    return result


def is_grounded(value: str, text: str) -> bool:
    """True when ``value`` is supported by ``text``.

    A compact substring match is preferred; otherwise every token of the value
    must occur in the source. This rejects invented values such as a company or
    date the user never mentioned.
    """
    compact_value = re.sub(r"\s+", "", value.lower())
    compact_text = re.sub(r"\s+", "", text.lower())
    if not compact_value:
        return False
    if compact_value in compact_text:
        return True

    tokens = [
        token for token in _TOKEN.findall(value.lower()) if len(token) > 1 or token.isdigit()
    ]
    if not tokens:
        return False
    text_tokens = set(_TOKEN.findall(text.lower()))
    return all(token in text_tokens for token in tokens)
