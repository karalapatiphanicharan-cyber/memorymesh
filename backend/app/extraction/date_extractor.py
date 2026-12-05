"""Temporal expression extraction.

Only unambiguous dates are resolved. ``last month``, ``since January`` and
``started learning`` keep their wording and leave the dates empty: guessing a
precise day would fabricate information. Explicit years resolve to year bounds
and explicit month+year to month bounds, which is documented in the API and in
``docs/ai-extraction-architecture.md``.
"""

from __future__ import annotations

import calendar
import re
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, time

from app.utils.object_id import utcnow

MONTHS: dict[str, int] = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "sept": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}

_MONTH_PATTERN = "|".join(sorted(MONTHS, key=len, reverse=True))
_TOKEN = rf"(?:(?:19|20)\d{{2}}-\d{{2}}-\d{{2}}|(?:{_MONTH_PATTERN})(?:\s+(?:19|20)\d{{2}})?|(?:19|20)\d{{2}})"

_RANGE = re.compile(
    rf"\b(?:from|between)\s+(?P<start>{_TOKEN})\s+(?:to|and|until|till)\s+(?P<end>{_TOKEN})\b",
    re.IGNORECASE,
)
_YEAR_RANGE = re.compile(r"\b(?P<start>(?:19|20)\d{2})\s*[-–]\s*(?P<end>(?:19|20)\d{2})\b")
_SINCE = re.compile(rf"\b(?:since|starting)\s+(?P<start>{_TOKEN})\b", re.IGNORECASE)
_UNTIL = re.compile(rf"\b(?:until|till|up to)\s+(?P<end>{_TOKEN})\b", re.IGNORECASE)
_ISO = re.compile(r"\b(?P<date>(?:19|20)\d{2}-\d{2}-\d{2})\b")
_IN = re.compile(
    rf"\bin\s+(?P<when>(?:{_MONTH_PATTERN})(?:\s+(?:19|20)\d{{2}})?|(?:19|20)\d{{2}})\b",
    re.IGNORECASE,
)
_CURRENT = re.compile(r"\b(?:currently|right now|at the moment|these days|now)\b", re.IGNORECASE)
_PREVIOUS = re.compile(r"\b(?:previously|used to|no longer|formerly)\b", re.IGNORECASE)
_RELATIVE = re.compile(
    r"\b(?:last\s+(?:month|year|week|summer)|recently|yesterday|today|next\s+(?:month|year))\b",
    re.IGNORECASE,
)
_STARTED = re.compile(
    r"\b(?:started|began)\s+(?:learning|working|studying|using)?\b", re.IGNORECASE
)


@dataclass(frozen=True)
class Temporal:
    valid_from: datetime | None = None
    valid_to: datetime | None = None
    temporal_expression: str | None = None

    def as_dict(self) -> dict:
        return asdict(self)


def _start_of_year(year: int) -> datetime:
    return datetime(year, 1, 1, tzinfo=UTC)


def _end_of_year(year: int) -> datetime:
    return datetime(year, 12, 31, 23, 59, 59, 999999, tzinfo=UTC)


def _start_of_month(year: int, month: int) -> datetime:
    return datetime(year, month, 1, tzinfo=UTC)


def _end_of_month(year: int, month: int) -> datetime:
    day = calendar.monthrange(year, month)[1]
    return datetime.combine(
        datetime(year, month, day).date(), time.max, tzinfo=UTC
    )


def _parse_token(token: str) -> tuple[int, int] | None:
    """Return ``(year, month)`` for an explicit month/year token."""
    cleaned = token.strip().lower()
    if re.fullmatch(r"(?:19|20)\d{2}", cleaned):
        return int(cleaned), 0
    match = re.fullmatch(rf"({_MONTH_PATTERN})\s+((?:19|20)\d{{2}})", cleaned)
    if match:
        return int(match.group(2)), MONTHS[match.group(1)]
    return None


def _start_bound(token: str) -> datetime | None:
    cleaned = token.strip()
    iso = re.fullmatch(r"((?:19|20)\d{2})-(\d{2})-(\d{2})", cleaned)
    if iso:
        return datetime(int(iso.group(1)), int(iso.group(2)), int(iso.group(3)), tzinfo=UTC)
    parsed = _parse_token(cleaned)
    if parsed is None:
        return None
    year, month = parsed
    return _start_of_year(year) if month == 0 else _start_of_month(year, month)


def _end_bound(token: str) -> datetime | None:
    cleaned = token.strip()
    iso = re.fullmatch(r"((?:19|20)\d{2})-(\d{2})-(\d{2})", cleaned)
    if iso:
        return datetime.combine(
            datetime(int(iso.group(1)), int(iso.group(2)), int(iso.group(3))).date(),
            time.max,
            tzinfo=UTC,
        )
    parsed = _parse_token(cleaned)
    if parsed is None:
        return None
    year, month = parsed
    return _end_of_year(year) if month == 0 else _end_of_month(year, month)


def _expression(match: re.Match[str]) -> str:
    return re.sub(r"\s+", " ", match.group(0)).strip(" .,;:")


def extract_temporal(text: str, reference: datetime | None = None) -> Temporal:
    """Extract one temporal expression from ``text``.

    The most specific expression wins: ranges, then since/until, then a single
    date/year, then relative wording, then present/past markers.
    """
    now = reference or utcnow()

    match = _RANGE.search(text)
    if match:
        return Temporal(
            valid_from=_start_bound(match.group("start")),
            valid_to=_end_bound(match.group("end")),
            temporal_expression=_expression(match),
        )

    match = _YEAR_RANGE.search(text)
    if match:
        return Temporal(
            valid_from=_start_of_year(int(match.group("start"))),
            valid_to=_end_of_year(int(match.group("end"))),
            temporal_expression=_expression(match),
        )

    match = _SINCE.search(text)
    if match:
        return Temporal(
            valid_from=_start_bound(match.group("start")),
            temporal_expression=_expression(match),
        )

    match = _UNTIL.search(text)
    if match:
        return Temporal(
            valid_to=_end_bound(match.group("end")),
            temporal_expression=_expression(match),
        )

    match = _ISO.search(text)
    if match:
        return Temporal(
            valid_from=_start_bound(match.group("date")),
            temporal_expression=_expression(match),
        )

    match = _IN.search(text)
    if match:
        when = match.group("when")
        parsed = _parse_token(when)
        return Temporal(
            valid_from=_start_bound(when) if parsed else None,
            temporal_expression=_expression(match),
        )

    for pattern, marker in ((_CURRENT, "from"), (_PREVIOUS, "to")):
        match = pattern.search(text)
        if match:
            return Temporal(
                valid_from=now if marker == "from" else None,
                valid_to=now if marker == "to" else None,
                temporal_expression=_expression(match),
            )

    match = _RELATIVE.search(text)
    if match:
        return Temporal(temporal_expression=_expression(match))

    match = _STARTED.search(text)
    if match:
        return Temporal(temporal_expression=_expression(match))

    return Temporal()
