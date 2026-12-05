"""Conflict record endpoints and reviewer decisions."""

from datetime import date

from fastapi import APIRouter, Depends, Query, status

from app.api.dependencies import Services, get_services
from app.models.conflict import ConflictStatus, ConflictType
from app.schemas.common import PageResponse
from app.schemas.conflict import (
    ConflictCreate,
    ConflictResponse,
    ConflictResolutionResponse,
    ConflictStatsResponse,
    ConflictUpdate,
)
from app.utils.pagination import Pagination, pagination_params

router = APIRouter(prefix="/conflicts", tags=["conflicts"])


@router.post(
    "",
    response_model=ConflictResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a conflict between two memories",
)
def create_conflict(
    payload: ConflictCreate, services: Services = Depends(get_services)
) -> ConflictResponse:
    return ConflictResponse(**services.conflicts.create(payload))


@router.get("", response_model=PageResponse[ConflictResponse], summary="List conflicts")
def list_conflicts(
    pagination: Pagination = Depends(pagination_params),
    status_filter: ConflictStatus | None = Query(default=None, alias="status"),
    conflict_type: ConflictType | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    services: Services = Depends(get_services),
) -> PageResponse[ConflictResponse]:
    items, total = services.conflicts.list(
        pagination,
        status=status_filter.value if status_filter else None,
        conflict_type=conflict_type.value if conflict_type else None,
        date_from=date_from,
        date_to=date_to,
    )
    return PageResponse[ConflictResponse](
        items=[ConflictResponse(**item) for item in items],
        total=total,
        page=pagination.page,
        limit=pagination.limit,
        pages=-(-total // pagination.limit) if pagination.limit else 0,
    )


@router.get("/stats", response_model=ConflictStatsResponse, summary="Conflict counts")
def conflict_stats(services: Services = Depends(get_services)) -> ConflictStatsResponse:
    return ConflictStatsResponse(**services.conflicts.stats())


@router.get("/{conflict_id}", response_model=ConflictResponse, summary="Get a conflict")
def get_conflict(
    conflict_id: str, services: Services = Depends(get_services)
) -> ConflictResponse:
    return ConflictResponse(**services.conflicts.get(conflict_id))


@router.patch(
    "/{conflict_id}",
    response_model=ConflictResolutionResponse,
    summary="Resolve, dispute or reject a conflict",
)
def update_conflict(
    conflict_id: str,
    payload: ConflictUpdate,
    services: Services = Depends(get_services),
) -> ConflictResolutionResponse:
    conflict, message, affected = services.conflicts.update(conflict_id, payload)
    return ConflictResolutionResponse(
        conflict=ConflictResponse(**conflict),
        message=message,
        affected_memory_ids=affected,
    )
