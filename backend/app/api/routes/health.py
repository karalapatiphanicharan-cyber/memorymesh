"""Liveness, readiness and legacy health endpoints.

``/health`` is a cheap process-liveness probe. ``/ready`` is a dependency probe
that only pings MongoDB; it never loads an embedding model or probes Ollama.
The legacy ``/api/health`` keeps its original database-aware payload.
"""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.database.connection import database
from app.utils.object_id import utcnow

#: Mounted at the application root (no /api prefix).
public_router = APIRouter(tags=["system"])

#: Mounted under /api for backwards compatibility.
router = APIRouter(tags=["health"])


@public_router.get("/health", summary="Process liveness")
def liveness() -> dict:
    settings = get_settings()
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
        "timestamp": utcnow(),
    }


@public_router.get(
    "/ready",
    summary="Readiness (required dependencies)",
    responses={503: {"description": "A required dependency is unavailable"}},
)
def readiness() -> JSONResponse:
    settings = get_settings()
    database_status = database.ping()
    ready = bool(database_status["connected"])
    body = {
        "status": "ready" if ready else "not_ready",
        "version": settings.app_version,
        "environment": settings.environment,
        "timestamp": utcnow().isoformat().replace("+00:00", "Z"),
        "checks": {
            "database": {
                "connected": ready,
                "latency_ms": database_status.get("latency_ms"),
            }
        },
    }
    return JSONResponse(status_code=200 if ready else 503, content=body)


@router.get("/health", summary="Application and database health (legacy)")
def health() -> dict:
    settings = get_settings()
    database_status = database.ping()
    return {
        "status": "ok" if database_status["connected"] else "degraded",
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
        "timestamp": utcnow(),
        "database": database_status,
    }
