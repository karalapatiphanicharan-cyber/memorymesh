"""Memory CRUD, history, statistics and per-memory events."""

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query, status

from app.models.memory import MemoryCategory, MemoryStatus
from app.schemas.common import PageResponse, SuccessResponse
from app.schemas.event import EventResponse
from app.schemas.memory import (
    MemoryCreate,
    MemoryHistoryResponse,
    MemoryResponse,
    MemoryStatsResponse,
    MemoryUpdate,
)
from app.schemas.retrieval import RelatedMemoryResponse
from app.api.dependencies import Services, get_services
from app.utils.pagination import Pagination, pagination_params

router = APIRouter(prefix="/memories", tags=["memories"])


@router.post(
    "",
    response_model=MemoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a memory",
)
def create_memory(
    payload: MemoryCreate, services: Services = Depends(get_services)
) -> MemoryResponse:
    return MemoryResponse(**services.memories.create(payload))


@router.get("", response_model=PageResponse[MemoryResponse], summary="List memories")
def list_memories(
    pagination: Pagination = Depends(pagination_params),
    search: str | None = Query(default=None, max_length=200, description="Free-text search."),
    category: MemoryCategory | None = None,
    status_filter: MemoryStatus | None = Query(default=None, alias="status"),
    source: str | None = Query(default=None, max_length=64),
    date_from: date | None = None,
    date_to: date | None = None,
    sort_by: Literal[
        "updated_at", "created_at", "confidence", "attribute", "subject"
    ] = "updated_at",
    sort_order: Literal["asc", "desc"] = "desc",
    services: Services = Depends(get_services),
) -> PageResponse[MemoryResponse]:
    items, total = services.memories.list(
        pagination,
        search=search,
        category=category.value if category else None,
        status=status_filter.value if status_filter else None,
        source=source,
        date_from=date_from,
        date_to=date_to,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return PageResponse[MemoryResponse](
        items=[MemoryResponse(**item) for item in items],
        total=total,
        page=pagination.page,
        limit=pagination.limit,
        pages=-(-total // pagination.limit) if pagination.limit else 0,
    )


@router.get("/stats", response_model=MemoryStatsResponse, summary="Memory counts by status")
def memory_stats(services: Services = Depends(get_services)) -> MemoryStatsResponse:
    return MemoryStatsResponse(**services.memories.stats())


@router.get("/{memory_id}", response_model=MemoryResponse, summary="Get one memory")
def get_memory(
    memory_id: str, services: Services = Depends(get_services)
) -> MemoryResponse:
    return MemoryResponse(**services.memories.get(memory_id))


@router.put("/{memory_id}", response_model=MemoryResponse, summary="Update a memory")
def update_memory(
    memory_id: str,
    payload: MemoryUpdate,
    services: Services = Depends(get_services),
) -> MemoryResponse:
    _, updated = services.memories.update(memory_id, payload)
    return MemoryResponse(**updated)


@router.delete(
    "/{memory_id}",
    response_model=SuccessResponse,
    summary="Archive a memory (soft delete)",
)
def archive_memory(
    memory_id: str, services: Services = Depends(get_services)
) -> SuccessResponse:
    archived = services.memories.archive(memory_id)
    return SuccessResponse(
        message=(
            "Memory archived. The record, its history and its relationships are "
            "retained for audit."
        ),
        id=archived["memory_id"],
    )


@router.get(
    "/{memory_id}/related",
    response_model=RelatedMemoryResponse,
    summary="Stored and semantically related memories",
)
def related_memories(
    memory_id: str,
    limit: int = Query(default=10, ge=1, le=25),
    include_semantic: bool = Query(default=True),
    threshold: float | None = Query(default=None, ge=0.0, le=1.0),
    services: Services = Depends(get_services),
) -> RelatedMemoryResponse:
    return RelatedMemoryResponse(
        **services.related.related(
            memory_id,
            limit=limit,
            include_semantic=include_semantic,
            threshold=threshold,
        )
    )


@router.get(
    "/{memory_id}/history",
    response_model=MemoryHistoryResponse,
    summary="Immutable version history for a memory",
)
def memory_history(
    memory_id: str, services: Services = Depends(get_services)
) -> MemoryHistoryResponse:
    memory, history = services.memories.history_for(memory_id)
    return MemoryHistoryResponse(
        memory_id=memory_id,
        memory=MemoryResponse(**memory),
        history=history,
    )


@router.get(
    "/{memory_id}/events",
    response_model=PageResponse[EventResponse],
    summary="Audit events for a memory",
)
def memory_events(
    memory_id: str,
    pagination: Pagination = Depends(pagination_params),
    services: Services = Depends(get_services),
) -> PageResponse[EventResponse]:
    items, total = services.memories.events_for(memory_id, pagination)
    return PageResponse[EventResponse](
        items=[EventResponse(**item) for item in items],
        total=total,
        page=pagination.page,
        limit=pagination.limit,
        pages=-(-total // pagination.limit) if pagination.limit else 0,
    )
