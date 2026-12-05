"""Identifier and timestamp helpers.

MongoDB's internal ``_id`` never leaves the service layer. Public identifiers
use an explicit, readable prefix plus a UUID fragment.
"""

from datetime import UTC, datetime
from uuid import uuid4


def new_id(prefix: str) -> str:
    """Return a unique public identifier such as ``mem_4F2A9C1D7E30``."""
    return f"{prefix}_{uuid4().hex[:12].upper()}"


def utcnow() -> datetime:
    """Timezone-aware UTC timestamp used for every server-side write."""
    return datetime.now(UTC)
