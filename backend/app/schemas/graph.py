"""Graph projection schemas.

The ``data`` object keeps the camelCase keys used by the Phase 2 React Flow
components (``memoryId``, ``conflictId``, ``updatedAt``).
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class GraphNodeData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    kind: Literal["entity", "memory", "conflict"]
    label: str
    attribute: str = ""
    value: str = ""
    status: str = ""
    category: str = ""
    confidence: float = 0.0
    memory_id: str | None = Field(default=None, alias="memoryId")
    conflict_id: str | None = Field(default=None, alias="conflictId")
    updated_at: str | None = Field(default=None, alias="updatedAt")


class GraphPosition(BaseModel):
    x: float
    y: float


class GraphNode(BaseModel):
    id: str
    type: Literal["entity", "memory", "conflict"]
    position: GraphPosition
    data: GraphNodeData


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    label: str
    relation_type: str
    type: str = "smoothstep"
    #: True for similarity suggestions; stored Phase 5 edges are authoritative.
    suggested: bool = False
    similarity_score: float | None = None


class GraphResponse(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]


class GraphFilters(BaseModel):
    category: str | None = None
    status: str | None = None
