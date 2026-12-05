"""FastAPI application factory for MemoryMesh."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pymongo.errors import PyMongoError

from app.api.routes import (
    analytics,
    candidates,
    chat,
    conflicts,
    conversations,
    embeddings,
    events,
    extraction,
    graph,
    health,
    memories,
    reasoning,
    relations,
    retrieval,
    system,
)
from app.config import get_settings
from app.database.connection import database
from app.logging_config import configure_logging
from app.middleware import RateLimitMiddleware, RequestContextMiddleware
from app.utils.exceptions import AppError
from app.utils.object_id import utcnow

logger = logging.getLogger(__name__)

OPENAPI_TAGS = [
    {"name": "system", "description": "Liveness, readiness and safe capability status."},
    {"name": "memories", "description": "Memory CRUD, immutable history and stats."},
    {"name": "conflicts", "description": "Conflict review and resolution."},
    {"name": "extraction", "description": "AI-assisted candidate extraction."},
    {"name": "retrieval", "description": "Semantic search and evidence-backed answers."},
    {"name": "conversations", "description": "Conversation CRUD and message history."},
    {"name": "chat", "description": "Multi-turn chat and reviewed memory proposals."},
]


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level, json_logs=settings.json_logs)
    settings.validate_runtime()
    logger.info(
        "Starting %s %s (%s)",
        settings.app_name,
        settings.app_version,
        settings.environment,
    )
    connected = database.connect()
    if not connected:
        logger.error(
            "Starting without MongoDB; /ready will report not ready and data routes will return 503"
        )
    try:
        yield
    finally:
        database.disconnect()
        logger.info("MongoDB connection closed; shutdown complete")


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Conflict-aware long-term memory backend: memories, immutable history, "
            "relationships, conflicts, audit events, graph projection, analytics, "
            "AI-assisted fact extraction, deterministic conflict resolution with "
            "temporal reasoning, local semantic retrieval with evidence-backed "
            "answers, and multi-turn chat with reviewed memory proposals."
        ),
        lifespan=lifespan,
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url="/redoc" if settings.docs_enabled else None,
        openapi_url="/openapi.json" if settings.docs_enabled else None,
        openapi_tags=OPENAPI_TAGS,
        responses={
            429: {
                "description": "Rate limit exceeded",
                "content": {
                    "application/json": {
                        "example": {
                            "error": {
                                "code": "RATE_LIMITED",
                                "message": "Too many requests. Please wait and try again.",
                                "details": {"retry_after_seconds": 12},
                            }
                        }
                    }
                },
            },
            500: {"description": "Unexpected server error"},
            503: {"description": "A required dependency is unavailable"},
        },
    )

    # Middleware runs in reverse registration order: CORS is outermost so even
    # rate-limit and size-limit errors carry CORS headers; the request context
    # wraps the limiter so every response gets a request ID and security headers.
    app.add_middleware(RateLimitMiddleware, settings=settings)
    app.add_middleware(RequestContextMiddleware, settings=settings)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Accept", "Content-Type", "X-Request-ID"],
        expose_headers=[
            "X-Request-ID",
            "X-Response-Time-ms",
            "X-RateLimit-Limit",
            "X-RateLimit-Remaining",
        ],
        max_age=600,
    )

    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                }
            },
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details = [
            {
                "field": ".".join(str(part) for part in error.get("loc", [])),
                "message": error.get("msg", "Invalid value"),
                "type": error.get("type", "value_error"),
            }
            for error in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "The request body or query parameters are invalid.",
                    "details": details,
                }
            },
        )

    @app.exception_handler(PyMongoError)
    async def handle_mongo_error(_: Request, exc: PyMongoError) -> JSONResponse:
        # Log only the exception class: driver messages can include topology
        # details and, in rare cases, connection-string fragments.
        logger.error("MongoDB operation failed (%s)", type(exc).__name__)
        return JSONResponse(
            status_code=503,
            content={
                "error": {
                    "code": "DATABASE_ERROR",
                    "message": "The database is temporarily unavailable.",
                    "details": None,
                }
            },
        )

    @app.exception_handler(Exception)
    async def handle_unexpected(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled application error", exc_info=exc)
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "An unexpected error occurred.",
                    "details": None,
                }
            },
        )

    app.include_router(health.public_router)

    for router in (
        health.router,
        system.router,
        memories.router,
        relations.router,
        conflicts.router,
        events.router,
        graph.router,
        analytics.router,
        extraction.router,
        candidates.router,
        reasoning.router,
        embeddings.router,
        retrieval.router,
        conversations.router,
        chat.router,
    ):
        app.include_router(router, prefix="/api")

    @app.get("/", include_in_schema=False)
    def root() -> dict:
        return {
            "service": settings.app_name,
            "version": settings.app_version,
            "environment": settings.environment,
            "docs": "/docs" if settings.docs_enabled else None,
            "health": "/health",
            "readiness": "/ready",
            "status": "/api/system/status",
            "api": "/api",
            "timestamp": utcnow(),
        }

    return app


app = create_app()
