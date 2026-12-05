"""Deterministic fallback extraction.

This is a small, transparent rule set for common first-person patterns. It is
not a general natural-language parser: statements outside these patterns yield
no candidates and the caller is asked for a clearer sentence. Every rule
records the sentence it matched as ``source_text`` and never adds a value that
is absent from that sentence.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable

from app.extraction.confidence import EXPLICIT_STATEMENT, LISTED_FACT, for_rule
from app.extraction.date_extractor import extract_temporal
from app.extraction.normalizer import (
    canonical_attribute,
    normalize_value,
    split_values,
)
from app.extraction.validator import CandidateValidationError, validate_candidate
from app.models.memory import MemoryCategory

LANGUAGES = {
    "python",
    "java",
    "javascript",
    "typescript",
    "c",
    "c++",
    "c#",
    "go",
    "golang",
    "rust",
    "ruby",
    "php",
    "swift",
    "kotlin",
    "scala",
    "sql",
    "r",
}
FRAMEWORKS = {
    "react",
    "next.js",
    "nextjs",
    "vue",
    "angular",
    "svelte",
    "django",
    "flask",
    "fastapi",
    "spring",
    "express",
    "node",
    "node.js",
    "tailwind",
}
TOOLS = {
    "docker",
    "kubernetes",
    "aws",
    "azure",
    "gcp",
    "linux",
    "git",
    "github",
    "figma",
    "mongodb",
    "postgresql",
    "mysql",
    "redis",
}

CONTEXT = {
    MemoryCategory.EDUCATION: "education background",
    MemoryCategory.SKILLS: "technical skills",
    MemoryCategory.WORK: "employment",
    MemoryCategory.PROJECTS: "current project",
    MemoryCategory.PREFERENCES: "preferences",
    MemoryCategory.PERSONAL: "personal details",
    MemoryCategory.GOALS: "career plans",
    MemoryCategory.INTERESTS: "interests",
    MemoryCategory.TECHNOLOGY: "tools and technology",
}

_CLAUSE_SPLIT = re.compile(r"(?<=[.!?])\s+")
_NEGATION = re.compile(
    r"(?:stopped|quit|no\s+longer|never|not|don't|do\s+not)\s+$", re.IGNORECASE
)
_TAIL = re.compile(
    r",?\s+(?:and|but)\s+(?:i\b|i'm\b|currently\b|now\b)", re.IGNORECASE
)
_COMMA_TAIL = re.compile(r",\s*(?:and\s+)?(?:currently|now|i)\b", re.IGNORECASE)


def _strip_temporal(value: str) -> str:
    temporal = extract_temporal(value)
    if temporal.temporal_expression:
        value = re.sub(
            re.escape(temporal.temporal_expression), "", value, count=1, flags=re.IGNORECASE
        )
    return value


def _clean_value(raw: str) -> str:
    value = _CLAUSE_SPLIT.split(raw)[0]
    value = _TAIL.split(value)[0]
    value = _COMMA_TAIL.split(value)[0]
    value = _strip_temporal(value)
    value = re.sub(r"\s+(?:too|also|as well)\s*$", "", value, flags=re.IGNORECASE)
    return value.strip(" ,.;:")


def _skill_attribute(value: str, *, learning: bool) -> str:
    lowered = value.casefold()
    if lowered in LANGUAGES or any(lang in lowered.split() for lang in LANGUAGES):
        return "Programming Language"
    if learning and any(framework in lowered for framework in FRAMEWORKS):
        return "Learning Framework"
    return "Skill"


def _negated(sentence: str, start: int) -> bool:
    return bool(_NEGATION.search(sentence[max(0, start - 24) : start]))


@dataclass(frozen=True)
class Rule:
    key: str
    pattern: re.Pattern[str]
    handler: Callable[[re.Match[str], str], list[dict]]


def _candidate(
    *,
    attribute: str,
    value: str,
    category: MemoryCategory,
    sentence: str,
    confidence: float,
    context: str | None = None,
    temporal_text: str | None = None,
) -> dict | None:
    cleaned = normalize_value(_clean_value(value))
    if not cleaned:
        return None
    try:
        return validate_candidate(
            subject="User",
            attribute=canonical_attribute(attribute),
            value=cleaned,
            category=category,
            confidence=confidence,
            temporal=extract_temporal(temporal_text or sentence).as_dict(),
            source_text=sentence,
            context=context or CONTEXT.get(category, ""),
        )
    except CandidateValidationError:
        return None


# --------------------------------------------------------------------- handlers
def _education_student(match: re.Match[str], sentence: str) -> list[dict]:
    value = f"{match.group('value').strip()} student"
    candidate = _candidate(
        attribute="Education",
        value=value,
        category=MemoryCategory.EDUCATION,
        sentence=sentence,
        confidence=for_rule(),
        temporal_text=match.group(0),
    )
    return [candidate] if candidate else []


def _education_study(match: re.Match[str], sentence: str) -> list[dict]:
    candidate = _candidate(
        attribute="Education",
        value=match.group("value"),
        category=MemoryCategory.EDUCATION,
        sentence=sentence,
        confidence=for_rule(),
        temporal_text=match.group(0),
    )
    return [candidate] if candidate else []


def _skills(match: re.Match[str], sentence: str) -> list[dict]:
    if _negated(sentence, match.start()):
        return []
    raw = _clean_value(match.group("value"))
    if not raw:
        return []
    values = split_values(raw)
    verb = match.group(0).lower()
    learning = "learn" in verb or "started" in verb
    temporal_text = _TAIL.split(match.group("value"))[0]
    results: list[dict] = []
    for item in values:
        attribute = _skill_attribute(item, learning=learning)
        candidate = _candidate(
            attribute=attribute,
            value=item,
            category=MemoryCategory.SKILLS,
            sentence=sentence,
            confidence=for_rule(LISTED_FACT if len(values) > 1 else EXPLICIT_STATEMENT),
            context="learning" if learning else "technical skills",
            temporal_text=temporal_text,
        )
        if candidate:
            results.append(candidate)
    return results


def _work(match: re.Match[str], sentence: str) -> list[dict]:
    if _negated(sentence, match.start()):
        return []
    value = re.split(r"\s+as\s+", _clean_value(match.group("value")), maxsplit=1)[0]
    candidate = _candidate(
        attribute="Employer",
        value=value,
        category=MemoryCategory.WORK,
        sentence=sentence,
        confidence=for_rule(),
        context="employment",
        temporal_text=match.group(0),
    )
    return [candidate] if candidate else []


def _location(match: re.Match[str], sentence: str) -> list[dict]:
    candidate = _candidate(
        attribute="Location",
        value=match.group("value"),
        category=MemoryCategory.PERSONAL,
        sentence=sentence,
        confidence=for_rule(),
        context="location",
        temporal_text=match.group(0),
    )
    return [candidate] if candidate else []


def _preference(match: re.Match[str], sentence: str) -> list[dict]:
    raw = _clean_value(match.group("value"))
    lowered = raw.casefold()
    ui = any(
        word in lowered
        for word in ("theme", "dark mode", "light mode", "ui", "interface")
    )
    candidate = _candidate(
        attribute="UI Preference" if ui else "Preference",
        value=raw,
        category=MemoryCategory.PREFERENCES,
        sentence=sentence,
        confidence=for_rule(),
        context="preferences",
        temporal_text=match.group(0),
    )
    return [candidate] if candidate else []


def _interest(match: re.Match[str], sentence: str) -> list[dict]:
    candidate = _candidate(
        attribute="Interest",
        value=match.group("value"),
        category=MemoryCategory.INTERESTS,
        sentence=sentence,
        confidence=for_rule(),
        context="interests",
        temporal_text=match.group(0),
    )
    return [candidate] if candidate else []


def _goal(match: re.Match[str], sentence: str) -> list[dict]:
    raw = re.sub(r"^become\s+", "", _clean_value(match.group("value")), flags=re.IGNORECASE)
    candidate = _candidate(
        attribute="Career Goal",
        value=raw,
        category=MemoryCategory.GOALS,
        sentence=sentence,
        confidence=for_rule(),
        context="career plans",
        temporal_text=match.group(0),
    )
    return [candidate] if candidate else []


def _project(match: re.Match[str], sentence: str) -> list[dict]:
    candidate = _candidate(
        attribute="Current Project",
        value=match.group("value"),
        category=MemoryCategory.PROJECTS,
        sentence=sentence,
        confidence=for_rule(),
        context="current project",
        temporal_text=match.group(0),
    )
    return [candidate] if candidate else []


def _technology(match: re.Match[str], sentence: str) -> list[dict]:
    raw = _clean_value(match.group("value"))
    if not raw:
        return []
    temporal_text = _TAIL.split(match.group("value"))[0]
    results: list[dict] = []
    for item in split_values(raw):
        lowered = item.casefold()
        if lowered in LANGUAGES:
            attribute, category = "Programming Language", MemoryCategory.SKILLS
        elif any(tool in lowered for tool in TOOLS):
            attribute, category = "Technology", MemoryCategory.TECHNOLOGY
        else:
            attribute, category = "Technology", MemoryCategory.TECHNOLOGY
        candidate = _candidate(
            attribute=attribute,
            value=item,
            category=category,
            sentence=sentence,
            confidence=for_rule(LISTED_FACT),
            context="tools and technology",
            temporal_text=temporal_text,
        )
        if candidate:
            results.append(candidate)
    return results


def _name(match: re.Match[str], sentence: str) -> list[dict]:
    candidate = _candidate(
        attribute="Name",
        value=match.group("value"),
        category=MemoryCategory.PERSONAL,
        sentence=sentence,
        confidence=for_rule(),
        context="personal details",
    )
    return [candidate] if candidate else []


def _age(match: re.Match[str], sentence: str) -> list[dict]:
    candidate = _candidate(
        attribute="Age",
        value=match.group("value"),
        category=MemoryCategory.PERSONAL,
        sentence=sentence,
        confidence=for_rule(),
        context="personal details",
    )
    return [candidate] if candidate else []


RULES: tuple[Rule, ...] = (
    Rule(
        "education_student",
        re.compile(
            r"\b(?:i\s+am\s+|i'm\s+)(?:currently\s+)?(?:a|an)\s+(?P<value>[^,.]+?)\s+student\b",
            re.IGNORECASE,
        ),
        _education_student,
    ),
    Rule(
        "education_study",
        re.compile(
            r"\b(?:i\s+study|i\s+am\s+studying|i'm\s+studying|i\s+am\s+pursuing|i'm\s+pursuing)\s+(?P<value>[^!?;]+)",
            re.IGNORECASE,
        ),
        _education_study,
    ),
    Rule(
        "education_degree",
        re.compile(
            r"\b(?:i\s+have|i\s+hold)\s+(?:a|an)\s+(?P<value>[^!?;]+?)\s+degree\b",
            re.IGNORECASE,
        ),
        _education_study,
    ),
    Rule(
        "skills",
        re.compile(
            r"\b(?:i\s+(?:am\s+)?|i'm\s+)?(?:know|learn(?:ing|ed)?|started\s+learning|"
            r"(?:have\s+)?experience\s+(?:in|with)|(?:am\s+)?proficient\s+in|"
            r"(?:am\s+)?familiar\s+with|focus(?:ing|ed)?\s+(?:only\s+)?on)\s+"
            r"(?P<value>[^!?;]+)",
            re.IGNORECASE,
        ),
        _skills,
    ),
    Rule(
        "focus_plain",
        re.compile(
            r"focus(?:ing|ed)?\s+(?:only\s+)?on\s+(?P<value>[^!?;]+)",
            re.IGNORECASE,
        ),
        _skills,
    ),
    Rule(
        "work",
        re.compile(
            r"\b(?:i\s+)?(?:work(?:ed)?\s+(?:at|for)|joined|am\s+employed\s+(?:at|by)|"
            r"am\s+working\s+(?:at|for))\s+(?P<value>[^!?;]+)",
            re.IGNORECASE,
        ),
        _work,
    ),
    Rule(
        "location",
        re.compile(
            r"\b(?:i\s+)?(?:live\s+in|am\s+based\s+in|moved\s+to|am\s+from)\s+"
            r"(?P<value>[^!?;]+)",
            re.IGNORECASE,
        ),
        _location,
    ),
    Rule(
        "preference",
        re.compile(
            r"\b(?:i\s+)?(?:prefer|like|love|enjoy)\s+(?P<value>[^!?;]+)",
            re.IGNORECASE,
        ),
        _preference,
    ),
    Rule(
        "interest",
        re.compile(
            r"\b(?:i\s+)?(?:am\s+interested\s+in|interested\s+in|am\s+passionate\s+about|"
            r"passionate\s+about)\s+(?P<value>[^!?;]+)",
            re.IGNORECASE,
        ),
        _interest,
    ),
    Rule(
        "goal",
        re.compile(
            r"\b(?:my\s+goal\s+is\s+to|i\s+want\s+to|i\s+aim\s+to|i\s+hope\s+to|"
            r"i\s+plan\s+to|i\s+aspire\s+to)\s+(?P<value>[^!?;]+)",
            re.IGNORECASE,
        ),
        _goal,
    ),
    Rule(
        "project",
        re.compile(
            r"\b(?:i\s+am\s+|i'm\s+)?(?:currently\s+)?(?:building|developing|"
            r"working\s+on)\s+(?P<value>[^!?;]+)",
            re.IGNORECASE,
        ),
        _project,
    ),
    Rule(
        "technology",
        re.compile(
            r"\b(?:i\s+)?(?:use|work\s+with)\s+(?P<value>[^!?;]+)",
            re.IGNORECASE,
        ),
        _technology,
    ),
    Rule(
        "name",
        re.compile(r"\bmy\s+name\s+is\s+(?P<value>[^!?;]+)", re.IGNORECASE),
        _name,
    ),
    Rule(
        "age",
        re.compile(
            r"\bi\s+am\s+(?P<value>\d{1,3})\s+years?\s+old\b", re.IGNORECASE
        ),
        _age,
    ),
)


class RuleExtractor:
    """Apply the supported patterns and return validated candidates."""

    def extract(
        self, text: str, source_type: str = "user_input"
    ) -> tuple[list[dict], list[str]]:
        if not text.strip():
            return [], []

        candidates: list[dict] = []
        warnings: list[str] = []
        seen: set[tuple[str, str]] = set()

        for sentence in _CLAUSE_SPLIT.split(text):
            sentence = sentence.strip()
            if not sentence:
                continue
            for rule in RULES:
                for match in rule.pattern.finditer(sentence):
                    try:
                        produced = rule.handler(match, sentence)
                    except CandidateValidationError as exc:
                        warnings.append(f"Skipped a {rule.key} match: {exc}")
                        continue
                    for candidate in produced:
                        key = (
                            candidate["attribute"].casefold(),
                            candidate["value"].casefold(),
                        )
                        if key in seen:
                            continue
                        seen.add(key)
                        candidate["source_type"] = source_type
                        candidates.append(candidate)

        return candidates, warnings
