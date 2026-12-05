"""Deterministic category mapping for the ten Phase 4 categories.

Rules prefer an explicit attribute mapping over a model suggestion. If no
mapping is confident the category is ``Other`` rather than a guess.
"""

from __future__ import annotations

import re

from app.extraction.normalizer import attribute_key, canonical_attribute
from app.models.memory import MemoryCategory

CATEGORY_ORDER: tuple[MemoryCategory, ...] = (
    MemoryCategory.EDUCATION,
    MemoryCategory.SKILLS,
    MemoryCategory.WORK,
    MemoryCategory.PROJECTS,
    MemoryCategory.PREFERENCES,
    MemoryCategory.PERSONAL,
    MemoryCategory.GOALS,
    MemoryCategory.INTERESTS,
    MemoryCategory.TECHNOLOGY,
    MemoryCategory.OTHER,
)

ATTRIBUTE_CATEGORIES: dict[str, MemoryCategory] = {
    "education": MemoryCategory.EDUCATION,
    "institution": MemoryCategory.EDUCATION,
    "programming language": MemoryCategory.SKILLS,
    "learning framework": MemoryCategory.SKILLS,
    "framework": MemoryCategory.SKILLS,
    "skill": MemoryCategory.SKILLS,
    "employer": MemoryCategory.WORK,
    "job title": MemoryCategory.WORK,
    "location": MemoryCategory.PERSONAL,
    "ui preference": MemoryCategory.PREFERENCES,
    "preference": MemoryCategory.PREFERENCES,
    "career goal": MemoryCategory.GOALS,
    "goal": MemoryCategory.GOALS,
    "current project": MemoryCategory.PROJECTS,
    "project": MemoryCategory.PROJECTS,
    "interest": MemoryCategory.INTERESTS,
    "technology": MemoryCategory.TECHNOLOGY,
    "name": MemoryCategory.PERSONAL,
    "age": MemoryCategory.PERSONAL,
}

#: Values that make a category obvious even when the attribute is unusual.
VALUE_KEYWORDS: dict[MemoryCategory, tuple[str, ...]] = {
    MemoryCategory.EDUCATION: (
        "b.tech",
        "btech",
        "b.e",
        "bsc",
        "b.sc",
        "m.tech",
        "mba",
        "bachelor",
        "master",
        "degree",
        "diploma",
        "student",
        "university",
        "college",
        "school",
        "cse",
        "computer science",
    ),
    MemoryCategory.SKILLS: (
        "python",
        "java",
        "javascript",
        "typescript",
        "react",
        "node",
        "django",
        "flask",
        "fastapi",
        "spring",
        "sql",
        "c++",
        "c#",
        "ruby",
        "php",
        "swift",
        "kotlin",
        "rust",
        "golang",
    ),
    MemoryCategory.TECHNOLOGY: (
        "docker",
        "kubernetes",
        "aws",
        "azure",
        "gcp",
        "linux",
        "git",
        "mongodb",
        "postgresql",
        "mysql",
        "redis",
        "figma",
    ),
    MemoryCategory.WORK: (
        "google",
        "microsoft",
        "amazon",
        "meta",
        "apple",
        "engineer at",
        "developer at",
    ),
    MemoryCategory.PROJECTS: ("project", "chatbot", "portfolio", "app", "website"),
    MemoryCategory.GOALS: ("become", "goal", "career", "aspire"),
    MemoryCategory.INTERESTS: ("hobby", "interested in", "passionate about"),
}


def coerce_category(value: str | None) -> MemoryCategory | None:
    """Accept ``Skills``, ``skills`` or ``SKILLS``; reject anything unknown."""
    if not value:
        return None
    needle = value.strip().casefold()
    for category in MemoryCategory:
        if category.value.casefold() == needle:
            return category
    return None


def categorize(
    attribute: str,
    value: str,
    hint: str | None = None,
) -> MemoryCategory:
    """Resolve a category without inventing confidence.

    Order: canonical attribute map -> value keyword -> validated model hint ->
    ``Other``. The model hint is only a fallback, because an attribute such as
    ``Programming Language`` is stronger evidence than a free-form suggestion.
    """
    canonical = canonical_attribute(attribute)
    mapped = ATTRIBUTE_CATEGORIES.get(attribute_key(canonical))
    if mapped:
        return mapped

    lowered = value.casefold()
    for category, keywords in VALUE_KEYWORDS.items():
        if any(
            re.search(
                rf"(?<![a-z0-9]){re.escape(keyword)}(?![a-z0-9])", lowered
            )
            for keyword in keywords
        ):
            return category

    hinted = coerce_category(hint)
    if hinted:
        return hinted

    return MemoryCategory.OTHER
