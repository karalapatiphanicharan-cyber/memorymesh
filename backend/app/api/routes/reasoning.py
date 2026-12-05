"""Candidate reasoning, review queue and confirmed resolution endpoints.

Analysis never writes a memory. Resolution is a separate, explicit call.
"""

from fastapi import APIRouter, Depends

from app.api.dependencies import Services, get_services
from app.schemas.common import PageResponse
from app.schemas.reasoning import ReasoningAnalysisResponse, ReasoningAnalyzeRequest
from app.schemas.resolution import (
    ReasoningClarifyRequest,
    ReasoningConfirmRequest,
    ReasoningResolutionResponse,
    ReasoningResolveRequest,
)
from app.utils.pagination import Pagination, pagination_params

router = APIRouter(prefix="/reasoning", tags=["reasoning"])


@router.get(
    "/review",
    response_model=PageResponse[ReasoningAnalysisResponse],
    summary="Candidates whose proposed decision needs manual review",
)
def review_queue(
    pagination: Pagination = Depends(pagination_params),
    services: Services = Depends(get_services),
) -> PageResponse[ReasoningAnalysisResponse]:
    items, total = services.reasoning.review(pagination)
    return PageResponse[ReasoningAnalysisResponse](
        items=[ReasoningAnalysisResponse(**item) for item in items],
        total=total,
        page=pagination.page,
        limit=pagination.limit,
        pages=-(-total // pagination.limit) if pagination.limit else 0,
    )


@router.post(
    "/analyze/{candidate_id}",
    response_model=ReasoningAnalysisResponse,
    summary="Match a candidate against existing memories (no writes to memories)",
)
def analyze_candidate(
    candidate_id: str,
    payload: ReasoningAnalyzeRequest | None = None,
    services: Services = Depends(get_services),
) -> ReasoningAnalysisResponse:
    return ReasoningAnalysisResponse(
        **services.reasoning.analyze(candidate_id, payload)
    )


@router.post(
    "/resolve/{candidate_id}",
    response_model=ReasoningResolutionResponse,
    summary="Execute an eligible decision",
)
def resolve_candidate(
    candidate_id: str,
    payload: ReasoningResolveRequest | None = None,
    services: Services = Depends(get_services),
) -> ReasoningResolutionResponse:
    return ReasoningResolutionResponse(
        **services.reasoning.resolve(
            candidate_id,
            decision=payload.decision if payload else None,
            note=payload.note if payload else None,
        )
    )


@router.post(
    "/{candidate_id}/confirm",
    response_model=ReasoningResolutionResponse,
    summary="Confirm the proposed decision and resolve it",
)
def confirm_candidate(
    candidate_id: str,
    payload: ReasoningConfirmRequest | None = None,
    services: Services = Depends(get_services),
) -> ReasoningResolutionResponse:
    return ReasoningResolutionResponse(
        **services.reasoning.confirm(
            candidate_id,
            decision=payload.decision if payload else None,
            note=payload.note if payload else None,
        )
    )


@router.post(
    "/{candidate_id}/clarify",
    response_model=ReasoningAnalysisResponse,
    summary="Record clarification and re-analyse the candidate",
)
def clarify_candidate(
    candidate_id: str,
    payload: ReasoningClarifyRequest,
    services: Services = Depends(get_services),
) -> ReasoningAnalysisResponse:
    return ReasoningAnalysisResponse(
        **services.reasoning.clarify(candidate_id, payload.clarification)
    )


@router.get(
    "/{candidate_id}",
    response_model=ReasoningAnalysisResponse,
    summary="Get the stored reasoning analysis",
)
def get_reasoning(
    candidate_id: str, services: Services = Depends(get_services)
) -> ReasoningAnalysisResponse:
    return ReasoningAnalysisResponse(**services.reasoning.get(candidate_id))
