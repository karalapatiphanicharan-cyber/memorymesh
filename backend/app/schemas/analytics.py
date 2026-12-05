"""Dashboard analytics schemas (snake_case, as specified for Phase 3)."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.memory import MemoryResponse


class CategoryCount(BaseModel):
    category: str
    count: int = Field(ge=0)


class StatusCount(BaseModel):
    status: str
    count: int = Field(ge=0)


class ActivityPoint(BaseModel):
    date: str
    created: int = Field(ge=0)
    updated: int = Field(ge=0)


class RecentActivityItem(BaseModel):
    event_id: str
    memory_id: str
    event_type: str
    summary: str
    timestamp: datetime


class TrendSet(BaseModel):
    total: float = 0.0
    current: float = 0.0
    historical: float = 0.0
    conflicts: float = 0.0


class DashboardAnalytics(BaseModel):
    total_memories: int = Field(ge=0)
    current_memories: int = Field(ge=0)
    historical_memories: int = Field(ge=0)
    disputed_memories: int = Field(ge=0)
    archived_memories: int = Field(ge=0)
    total_conflicts: int = Field(ge=0)
    pending_conflicts: int = Field(ge=0)
    resolved_conflicts: int = Field(ge=0)
    category_distribution: list[CategoryCount]
    status_distribution: list[StatusCount]
    seven_day_activity: list[ActivityPoint]
    recent_activity: list[RecentActivityItem]
    recent_memories: list[MemoryResponse]
    trends: TrendSet = Field(default_factory=TrendSet)
