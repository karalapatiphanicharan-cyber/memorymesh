"""Safe operational status for the UI and operators.

Only mode/availability information is returned. Credentials, connection
strings, filesystem paths, stack traces and raw provider errors never are.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter
from pymongo.errors import PyMongoError

from app.api.dependencies import get_extraction_engine
from app.config import get_settings
from app.database.collections import CONVERSATIONS, MEMORIES
from app.database.connection import database
from app.embeddings.model import get_embedding_model
from app.utils.object_id import utcnow

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/system", tags=["system"])


def _embedding_capability(settings) -> dict:
    model = get_embedding_model(settings.embedding_model, settings.embedding_device)
    state = model.status()
    available = bool(settings.embedding_enabled and state.get("error") is None)
    if not settings.embedding_enabled:
        status = "disabled"
        detail = "Embedding generation is disabled by configuration."
    elif state.get("error") is not None:
        status = "unavailable"
        detail = "The local embedding model failed to load. Semantic search is unavailable."
    elif state.get("loaded"):
        status = "ready"
        detail = "The local embedding model is loaded."
    else:
        status = "configured"
        detail = "The local embedding model loads lazily on first semantic request."

    return {
        "available": available,
        "status": status,
        "detail": detail,
        "model_name": settings.embedding_model,
        "device": settings.embedding_device,
        "loaded": bool(state.get("loaded")),
        "dimension": state.get("dimension"),
    }


def _llm_capability(settings) -> dict:
    try:
        state = get_extraction_engine().status()
    except Exception:  # pragma: no cover - defensive; status must never 500
        logger.warning("Could not read local LLM status", exc_info=True)
        return {
            "available": False,
            "provider": settings.extraction_provider_name,
            "model": settings.ollama_model,
            "detail": "Local model status could not be checked.",
        }

    available = bool(state.get("model_available"))
    fallback = bool(state.get("fallback_available"))
    if available:
        detail = "The configured local Ollama model is available."
    elif state.get("ollama_available"):
        detail = "Ollama is reachable but the configured model is not installed."
    else:
        detail = "Ollama is not reachable; deterministic fallbacks remain available."

    return {
        "available": available,
        "provider": state.get("active_provider"),
        "configured_provider": state.get("provider"),
        "model": state.get("model"),
        "fallback_available": fallback,
        "detail": detail,
    }


@router.get("/status", summary="Safe system status and active capabilities")
def system_status() -> dict:
    settings = get_settings()
    database_status = database.ping()
    connected = bool(database_status["connected"])

    embedding = _embedding_capability(settings)
    llm = _llm_capability(settings)

    counts: dict[str, int | None] = {"memories": None, "conversations": None}
    if connected:
        try:
            counts["memories"] = int(database.database[MEMORIES].estimated_document_count())
            counts["conversations"] = int(
                database.database[CONVERSATIONS].estimated_document_count()
            )
        except PyMongoError:
            logger.warning("Could not read collection counts for system status")

    semantic = connected and embedding["available"]
    llm_ready = connected and llm["available"]
    rules_ready = connected and bool(llm.get("fallback_available"))
    mode = "offline" if not connected else ("full" if semantic and llm_ready else "degraded")

    reasons: list[str] = []
    if not connected:
        reasons.append("MongoDB is unavailable; memory management is offline.")
    if connected and not semantic:
        reasons.append("Semantic retrieval and chat answers are unavailable.")
    if connected and not llm_ready:
        reasons.append("The local LLM is unavailable; deterministic fallbacks are active.")

    return {
        "api": {
            "status": "ok",
            "version": settings.app_version,
            "environment": settings.environment,
            "docs_enabled": settings.docs_enabled,
        },
        "mode": mode,
        "degraded_reasons": reasons,
        "database": {
            "connected": connected,
            "database": settings.database_name,
            "latency_ms": database_status.get("latency_ms"),
            "counts": counts,
        },
        "embeddings": embedding,
        "llm": llm,
        "capabilities": {
            "memory_crud": connected,
            "exact_search": connected,
            "semantic_search": semantic,
            "ai_extraction": llm_ready or rules_ready,
            "llm_answers": llm_ready,
            "chat_proposals": connected,
            "conversations": connected,
            "graph": connected,
        },
        "timestamp": utcnow(),
    }
