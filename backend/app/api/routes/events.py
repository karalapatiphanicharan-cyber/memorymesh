"""Append-only audit event endpoints (read-only by design)."""

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import Services, get_services
from app.models.event import EventType
from app.schemas.common import PageResponse
from app.schemas.event import EventResponse
from app.utils.pagination import Pagination, pagination_params

router = APIRouter(prefix="/events", tags=["events"])


@router.get("", response_model=PageResponse[EventResponse], summary="List audit events")
def list_events(
    pagination: Pagination = Depends(pagination_params),
    event_type: EventType | None = None,
    memory_id: str | None = Query(default=None, max_length=64),
    date_from: date | None = None,
    date_to: date | None = None,
    sort: Literal["asc", "desc"] = "desc",
    services: Services = Depends(get_services),
) -> PageResponse[EventResponse]:
    items, total = services.events.list(
        pagination,
        event_type=event_type.value if event_type else None,
        memory_id=memory_id,
        date_from=date_from,
        date_to=date_to,
        sort=sort,
    )
    return PageResponse[EventResponse](
        items=[EventResponse(**item) for item in items],
        total=total,
        page=pagination.page,
        limit=pagination.limit,
        pages=-(-total // pagination.limit) if pagination.limit else 0,
    )


@router.get("/{event_id}", response_model=EventResponse, summary="Get one audit event")
def get_event(event_id: str, services: Services = Depends(get_services)) -> EventResponse:
    return EventResponse(**services.events.get(event_id))
