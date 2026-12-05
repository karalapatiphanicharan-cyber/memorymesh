"""Explicit memory relationship endpoints."""

from fastapi import APIRouter, Depends, Query, status

from app.api.dependencies import Services, get_services
from app.models.relation import RelationType
from app.schemas.common import PageResponse, SuccessResponse
from app.schemas.relation import RelationCreate, RelationResponse
from app.utils.pagination import Pagination, pagination_params

router = APIRouter(prefix="/relations", tags=["relations"])


@router.post(
    "",
    response_model=RelationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a relationship between two memories",
)
def create_relation(
    payload: RelationCreate, services: Services = Depends(get_services)
) -> RelationResponse:
    return RelationResponse(**services.relations.create(payload))


@router.get("", response_model=PageResponse[RelationResponse], summary="List relationships")
def list_relations(
    pagination: Pagination = Depends(pagination_params),
    source_memory_id: str | None = Query(default=None, max_length=64),
    target_memory_id: str | None = Query(default=None, max_length=64),
    relation_type: RelationType | None = None,
    services: Services = Depends(get_services),
) -> PageResponse[RelationResponse]:
    items, total = services.relations.list(
        pagination,
        source_memory_id=source_memory_id,
        target_memory_id=target_memory_id,
        relation_type=relation_type.value if relation_type else None,
    )
    return PageResponse[RelationResponse](
        items=[RelationResponse(**item) for item in items],
        total=total,
        page=pagination.page,
        limit=pagination.limit,
        pages=-(-total // pagination.limit) if pagination.limit else 0,
    )


@router.get("/{relation_id}", response_model=RelationResponse, summary="Get a relationship")
def get_relation(
    relation_id: str, services: Services = Depends(get_services)
) -> RelationResponse:
    return RelationResponse(**services.relations.get(relation_id))


@router.delete(
    "/{relation_id}", response_model=SuccessResponse, summary="Delete a relationship"
)
def delete_relation(
    relation_id: str, services: Services = Depends(get_services)
) -> SuccessResponse:
    services.relations.delete(relation_id)
    return SuccessResponse(message="Relationship deleted.", id=relation_id)
