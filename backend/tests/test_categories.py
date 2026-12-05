"""Category mapping tests for all Phase 4 categories."""

from __future__ import annotations

import pytest

from app.extraction.categorizer import CATEGORY_ORDER, categorize, coerce_category
from app.extraction.normalizer import canonical_attribute
from app.models.memory import MemoryCategory


def test_all_ten_categories_are_available():
    assert [category.value for category in CATEGORY_ORDER] == [
        "Education",
        "Skills",
        "Work",
        "Projects",
        "Preferences",
        "Personal",
        "Goals",
        "Interests",
        "Technology",
        "Other",
    ]


@pytest.mark.parametrize(
    ("attribute", "value", "expected"),
    [
        ("Education", "B.Tech Computer Science", "Education"),
        ("Programming Language", "Python", "Skills"),
        ("Employer", "Google", "Work"),
        ("Current Project", "AI chatbot", "Projects"),
        ("UI Preference", "Dark themes", "Preferences"),
        ("Location", "Berlin", "Personal"),
        ("Career Goal", "AI engineer", "Goals"),
        ("Interest", "Machine learning", "Interests"),
        ("Technology", "Docker", "Technology"),
    ],
)
def test_attribute_mapping(attribute, value, expected):
    assert categorize(attribute, value).value == expected


def test_value_keywords_categorize_when_attribute_is_unusual():
    assert categorize("Thing", "Docker").value == "Technology"
    assert categorize("Thing", "B.Tech").value == "Education"


def test_unknown_facts_become_other_instead_of_guessing():
    assert categorize("Favourite colour", "teal").value == "Other"


def test_valid_model_hint_is_used_only_as_a_fallback():
    assert categorize("Profile detail", "something", "Personal").value == "Personal"
    # A strong attribute mapping wins over a contradictory hint.
    assert categorize("Programming Language", "Python", "Education").value == "Skills"


def test_category_input_is_case_insensitive():
    assert coerce_category("skills") is MemoryCategory.SKILLS
    assert coerce_category("SKILLS") is MemoryCategory.SKILLS
    assert coerce_category("nonsense") is None


def test_attribute_aliases_are_canonicalized():
    assert canonical_attribute("programming_language") == "Programming Language"
    assert canonical_attribute("EMPLOYER") == "Employer"
    assert canonical_attribute("career goal") == "Career Goal"
