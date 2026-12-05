"""Turn a natural-language question into retrieval parameters.

Inference is deliberately conservative. Explicit request values always win; a
question with conflicting temporal cues falls back to ``ALL`` and is flagged as
ambiguous instead of silently hiding historical memories.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class TemporalMode(str, Enum):
    CURRENT = "CURRENT"
    HISTORICAL = "HISTORICAL"
    ALL = "ALL"
    AUTO = "AUTO"


HISTORICAL_CUES: tuple[str, ...] = (
    "previously",
    "previous",
    "used to",
    "before",
    "earlier",
    "formerly",
    "past",
    "no longer",
    "historical",
    "last year",
    "back then",
    "at that time",
)

CURRENT_CUES: tuple[str, ...] = (
    "currently",
    "current",
    "now",
    "right now",
    "these days",
    "at the moment",
    "still",
    "today",
)

CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Education": (
        "study", "studying", "studied", "university", "college", "degree",
        "engineering", "school", "course", "education", "major",
    ),
    "Work": (
        "work", "working", "job", "employer", "company", "office", "role",
        "career", "profession", "internship",
    ),
    "Skills": ("skill", "skills", "know", "learn", "learning", "proficient"),
    "Projects": ("project", "projects", "building", "built", "app", "application"),
    "Preferences": ("prefer", "preference", "favourite", "favorite", "like", "theme"),
    "Goals": ("goal", "goals", "plan", "planning", "aspire", "aim"),
    "Interests": ("interest", "hobby", "hobbies", "enjoy"),
    "Technology": ("technology", "stack", "framework", "language", "python", "java"),
    "Personal": ("live", "living", "location", "city", "home", "born"),
}

_YEAR_PATTERN = re.compile(
    r"\b(?:in|during|from|since|before|after|around)\s+((?:19|20)\d{2})\b",
    re.IGNORECASE,
)


@dataclass
class ParsedQuery:
    text: str
    temporal_mode: TemporalMode
    category: str | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None
    historical_cue: bool = False
    current_cue: bool = False
    ambiguous: bool = False
    year: int | None = None
    reasons: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "temporal_mode": self.temporal_mode.value,
            "category_hint": self.category,
            "date_from": self.date_from.isoformat() if self.date_from else None,
            "date_to": self.date_to.isoformat() if self.date_to else None,
            "ambiguous_temporal_query": self.ambiguous,
            "notes": list(self.reasons),
        }


def infer_category(text: str) -> str | None:
    lowered = text.casefold()
    best: tuple[int, str] | None = None
    for category, keywords in CATEGORY_KEYWORDS.items():
        hits = sum(1 for keyword in keywords if re.search(rf"\b{re.escape(keyword)}\b", lowered))
        if hits and (best is None or hits > best[0]):
            best = (hits, category)
    return best[1] if best else None


def infer_temporal(text: str) -> tuple[TemporalMode, bool, bool, list[str]]:
    lowered = text.casefold()
    historical = any(cue in lowered for cue in HISTORICAL_CUES)
    current = any(cue in lowered for cue in CURRENT_CUES)
    reasons: list[str] = []
    if historical and current:
        reasons.append(
            "The question contains both current and historical cues; returning both."
        )
        return TemporalMode.ALL, historical, current, reasons
    if historical:
        reasons.append("Historical wording detected in the question.")
        return TemporalMode.HISTORICAL, historical, current, reasons
    if current:
        reasons.append("Current wording detected in the question.")
        return TemporalMode.CURRENT, historical, current, reasons
    return TemporalMode.AUTO, historical, current, reasons


def _year_window(text: str) -> tuple[int | None, datetime | None, datetime | None]:
    match = _YEAR_PATTERN.search(text)
    if not match:
        return None, None, None
    year = int(match.group(1))
    start = datetime(year, 1, 1, tzinfo=timezone.utc)
    end = datetime(year, 12, 31, 23, 59, 59, 999999, tzinfo=timezone.utc)
    return year, start, end


def parse_query(
    query: str,
    *,
    category: str | None = None,
    temporal_mode: TemporalMode | str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> ParsedQuery:
    """Combine explicit filters with conservative inference from the wording."""
    text = query.strip()
    requested = (
        TemporalMode(temporal_mode)
        if temporal_mode is not None
        else TemporalMode.AUTO
    )
    inferred, historical, current, reasons = infer_temporal(text)

    mode = inferred if requested is TemporalMode.AUTO else requested
    if requested is TemporalMode.AUTO and inferred is TemporalMode.AUTO:
        # Unknown validity must not hide history: search everything and let the
        # reranker prefer currently-valid memories.
        mode = TemporalMode.ALL
        reasons.append(
            "No temporal cue was found; searching current and historical memories."
        )

    year, year_from, year_to = _year_window(text)
    if date_from is None and date_to is None and year_from:
        date_from, date_to = year_from, year_to
        reasons.append(f"Restricted to the year {year} mentioned in the question.")

    return ParsedQuery(
        text=text,
        temporal_mode=mode,
        category=category or infer_category(text),
        date_from=date_from,
        date_to=date_to,
        historical_cue=historical,
        current_cue=current,
        ambiguous=historical and current,
        year=year,
        reasons=reasons,
    )
