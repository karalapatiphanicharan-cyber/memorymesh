"""Graph projection endpoint for the React Flow canvas."""

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import Services, get_services
from app.models.memory import MemoryCategory, MemoryStatus
from app.models.relation import RelationType
from app.schemas.graph import GraphResponse

router = APIRouter(prefix="/graph", tags=["graph"])


@router.get("", response_model=GraphResponse, summary="Memory graph for React Flow")
def get_graph(
    category: MemoryCategory | None = None,
    status_filter: MemoryStatus | None = Query(default=None, alias="status"),
    relation_type: RelationType | None = None,
    include_semantic: bool = Query(
        default=False,
        description="Append RELATED_TO suggestions derived from embedding similarity.",
    ),
    semantic_threshold: float | None = Query(default=None, ge=0.0, le=1.0),
    services: Services = Depends(get_services),
) -> GraphResponse:
    payload = services.graph.build(
        category=category.value if category else None,
        status=status_filter.value if status_filter else None,
        relation_type=relation_type.value if relation_type else None,
        include_semantic=include_semantic,
        semantic_threshold=semantic_threshold,
    )
    return GraphResponse(**payload)
