"""Semantic search and evidence-backed answer endpoints."""

from fastapi import APIRouter, Depends

from app.api.dependencies import Services, get_services
from app.schemas.retrieval import (
    RetrievalAnswerRequest,
    RetrievalAnswerResponse,
    RetrievalSearchRequest,
    RetrievalSearchResponse,
)

router = APIRouter(prefix="/retrieval", tags=["retrieval"])


@router.post(
    "/search",
    response_model=RetrievalSearchResponse,
    summary="Semantically search stored memories",
)
def semantic_search(
    payload: RetrievalSearchRequest,
    services: Services = Depends(get_services),
) -> RetrievalSearchResponse:
    return RetrievalSearchResponse(**services.retrieval.search(payload))


@router.post(
    "/answer",
    response_model=RetrievalAnswerResponse,
    summary="Answer a question from retrieved memories only",
)
def answer_question(
    payload: RetrievalAnswerRequest,
    services: Services = Depends(get_services),
) -> RetrievalAnswerResponse:
    return RetrievalAnswerResponse(**services.retrieval.answer(payload))
