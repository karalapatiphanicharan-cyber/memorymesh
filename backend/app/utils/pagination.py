"""Offset pagination helpers shared by every list endpoint."""

from dataclasses import dataclass
from math import ceil
from typing import Generic, Sequence, TypeVar

from fastapi import Query

from app.config import get_settings

T = TypeVar("T")


@dataclass(frozen=True)
class Pagination:
    page: int
    limit: int

    @property
    def skip(self) -> int:
        return (self.page - 1) * self.limit


def pagination_params(
    page: int = Query(1, ge=1, description="1-based page number."),
    limit: int = Query(
        20,
        ge=1,
        description="Items per page (bounded by MAX_PAGE_SIZE).",
    ),
) -> Pagination:
    settings = get_settings()
    bounded = min(limit, settings.max_page_size)
    return Pagination(page=page, limit=bounded)


class Page(Generic[T]):
    """Plain serializable page envelope."""

    def __init__(self, items: Sequence[T], total: int, page: int, limit: int) -> None:
        self.items = list(items)
        self.total = total
        self.page = page
        self.limit = limit

    def to_dict(self) -> dict:
        return {
            "items": self.items,
            "total": self.total,
            "page": self.page,
            "limit": self.limit,
            "pages": ceil(self.total / self.limit) if self.limit else 0,
        }
