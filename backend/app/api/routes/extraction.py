"""Stateless extraction, preview, processing and provider status."""

from fastapi import APIRouter, Depends

from app.api.dependencies import (
    Services,
    get_extraction_service,
    get_services,
)
from app.schemas.extraction import (
    ExtractionRequest,
    ExtractionResponse,
    ExtractionStatusResponse,
)
from app.services.extraction_service import ExtractionService

router = APIRouter(prefix="/extraction", tags=["extraction"])


@router.post(
    "/extract",
    response_model=ExtractionResponse,
    summary="Extract memory candidates without saving them",
)
def extract(
    payload: ExtractionRequest,
    service: ExtractionService = Depends(get_extraction_service),
) -> ExtractionResponse:
    return ExtractionResponse(
        **service.extract(payload.text, payload.source_type, payload.provider)
    )


@router.post(
    "/preview",
    response_model=ExtractionResponse,
    summary="Preview candidates without persisting them",
)
def preview(
    payload: ExtractionRequest,
    service: ExtractionService = Depends(get_extraction_service),
) -> ExtractionResponse:
    # Deliberately identical to /extract: preview must never write a candidate.
    return ExtractionResponse(
        **service.extract(payload.text, payload.source_type, payload.provider)
    )


@router.post(
    "/process",
    response_model=ExtractionResponse,
    summary="Extract and persist validated candidates for review",
)
def process(
    payload: ExtractionRequest,
    extraction: ExtractionService = Depends(get_extraction_service),
    services: Services = Depends(get_services),
) -> ExtractionResponse:
    return ExtractionResponse(
        **extraction.process(
            payload.text,
            payload.source_type,
            services.candidates,
            payload.provider,
        )
    )


@router.get(
    "/status",
    response_model=ExtractionStatusResponse,
    summary="Local model availability and fallback status",
)
def extraction_status(
    service: ExtractionService = Depends(get_extraction_service),
) -> ExtractionStatusResponse:
    return ExtractionStatusResponse(**service.engine.status())
