"""Candidate queue, inspection, approval and rejection."""

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import Services, get_services
from app.models.candidate import CandidateStatus
from app.models.memory import MemoryCategory
from app.schemas.candidate import (
    CandidateApprovalResponse,
    CandidateApproveRequest,
    CandidateRejectRequest,
    CandidateResponse,
)
from app.schemas.common import PageResponse
from app.utils.pagination import Pagination, pagination_params

router = APIRouter(prefix="/candidates", tags=["candidates"])


@router.get(
    "",
    response_model=PageResponse[CandidateResponse],
    summary="List extracted candidates",
)
def list_candidates(
    pagination: Pagination = Depends(pagination_params),
    status_filter: CandidateStatus | None = Query(default=None, alias="status"),
    category: MemoryCategory | None = None,
    services: Services = Depends(get_services),
) -> PageResponse[CandidateResponse]:
    items, total = services.candidates.list(
        pagination,
        status=status_filter.value if status_filter else None,
        category=category.value if category else None,
    )
    return PageResponse[CandidateResponse](
        items=[CandidateResponse(**item) for item in items],
        total=total,
        page=pagination.page,
        limit=pagination.limit,
        pages=-(-total // pagination.limit) if pagination.limit else 0,
    )


@router.get(
    "/{candidate_id}",
    response_model=CandidateResponse,
    summary="Get one candidate",
)
def get_candidate(
    candidate_id: str, services: Services = Depends(get_services)
) -> CandidateResponse:
    return CandidateResponse(**services.candidates.get(candidate_id))


@router.post(
    "/{candidate_id}/approve",
    response_model=CandidateApprovalResponse,
    summary="Approve a candidate and create its memory",
)
def approve_candidate(
    candidate_id: str,
    payload: CandidateApproveRequest | None = None,
    services: Services = Depends(get_services),
) -> CandidateApprovalResponse:
    candidate, memory = services.candidates.approve(candidate_id, payload)
    return CandidateApprovalResponse(
        candidate=CandidateResponse(**candidate),
        memory=memory,
    )


@router.post(
    "/{candidate_id}/reject",
    response_model=CandidateResponse,
    summary="Reject a candidate (kept for audit)",
)
def reject_candidate(
    candidate_id: str,
    payload: CandidateRejectRequest | None = None,
    services: Services = Depends(get_services),
) -> CandidateResponse:
    return CandidateResponse(**services.candidates.reject(candidate_id, payload))
