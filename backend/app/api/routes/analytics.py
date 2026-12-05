"""Dashboard analytics endpoint computed from MongoDB."""

from fastapi import APIRouter, Depends

from app.api.dependencies import Services, get_services
from app.schemas.analytics import DashboardAnalytics

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get(
    "/dashboard",
    response_model=DashboardAnalytics,
    summary="Dashboard statistics, distributions and recent activity",
)
def dashboard_analytics(services: Services = Depends(get_services)) -> DashboardAnalytics:
    return DashboardAnalytics(**services.analytics.dashboard())
