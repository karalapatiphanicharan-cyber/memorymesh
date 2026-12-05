"""Embedding generation, backfill and status endpoints."""

from fastapi import APIRouter, Depends

from app.api.dependencies import Services, get_services
from app.embeddings.model import EmbeddingModelUnavailable
from app.schemas.embeddings import (
    EmbeddingBackfillRequest,
    EmbeddingBackfillResponse,
    EmbeddingGenerateResponse,
    EmbeddingStatusResponse,
)
from app.utils.exceptions import EmbeddingUnavailableError

router = APIRouter(prefix="/embeddings", tags=["embeddings"])


@router.post(
    "/generate/{memory_id}",
    response_model=EmbeddingGenerateResponse,
    summary="Generate or refresh one memory embedding",
)
def generate_embedding(
    memory_id: str,
    force: bool = False,
    services: Services = Depends(get_services),
) -> EmbeddingGenerateResponse:
    try:
        result = services.embeddings.generate_for_memory(
            services.memories.get(memory_id), force=force
        )
    except EmbeddingModelUnavailable as exc:
        raise EmbeddingUnavailableError(
            "The local embedding model could not be loaded.",
            details={"reason": str(exc)},
        ) from exc
    record = result["record"]
    return EmbeddingGenerateResponse(
        memory_id=memory_id,
        status=result["status"],
        model_name=record["model_name"],
        embedding_dimension=record["embedding_dimension"],
        content_hash=record["content_hash"],
        updated_at=record["updated_at"],
    )


@router.post(
    "/backfill",
    response_model=EmbeddingBackfillResponse,
    summary="Embed stored memories in a bounded batch",
)
def backfill_embeddings(
    payload: EmbeddingBackfillRequest | None = None,
    services: Services = Depends(get_services),
) -> EmbeddingBackfillResponse:
    request = payload or EmbeddingBackfillRequest()
    try:
        summary = services.embeddings.backfill(
            force=request.force, limit=request.limit
        )
    except EmbeddingModelUnavailable as exc:
        raise EmbeddingUnavailableError(
            "The local embedding model could not be loaded.",
            details={"reason": str(exc)},
        ) from exc
    return EmbeddingBackfillResponse(**summary)


@router.get(
    "/status",
    response_model=EmbeddingStatusResponse,
    summary="Embedding coverage and model metadata",
)
def embedding_status(
    services: Services = Depends(get_services),
) -> EmbeddingStatusResponse:
    return EmbeddingStatusResponse(**services.embeddings.status())
