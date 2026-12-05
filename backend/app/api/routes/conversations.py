"""Conversation CRUD and message history (Phase 7)."""

from fastapi import APIRouter, Depends, Query, status

from app.api.dependencies import Services, get_services
from app.models.conversation import ConversationStatus
from app.schemas.chat import MemoryProposalResponse
from app.schemas.common import PageResponse, SuccessResponse
from app.schemas.conversation import (
    ConversationCreate,
    ConversationHistoryResponse,
    ConversationResponse,
    ConversationUpdate,
)
from app.utils.pagination import Pagination, pagination_params

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.post(
    "",
    response_model=ConversationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a conversation",
)
def create_conversation(
    payload: ConversationCreate | None = None,
    services: Services = Depends(get_services),
) -> ConversationResponse:
    return ConversationResponse(**services.conversations.create(payload))


@router.get(
    "",
    response_model=PageResponse[ConversationResponse],
    summary="List conversations, most recently updated first",
)
def list_conversations(
    pagination: Pagination = Depends(pagination_params),
    status_filter: ConversationStatus | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None, max_length=160),
    services: Services = Depends(get_services),
) -> PageResponse[ConversationResponse]:
    items, total = services.conversations.list(
        pagination,
        status=status_filter.value if status_filter else None,
        search=search,
    )
    return PageResponse[ConversationResponse](
        items=[ConversationResponse(**item) for item in items],
        total=total,
        page=pagination.page,
        limit=pagination.limit,
        pages=-(-total // pagination.limit) if pagination.limit else 0,
    )


@router.get(
    "/{conversation_id}",
    response_model=ConversationResponse,
    summary="Get one conversation",
)
def get_conversation(
    conversation_id: str, services: Services = Depends(get_services)
) -> ConversationResponse:
    return ConversationResponse(**services.conversations.get(conversation_id))


@router.patch(
    "/{conversation_id}",
    response_model=ConversationResponse,
    summary="Rename or archive a conversation",
)
def update_conversation(
    conversation_id: str,
    payload: ConversationUpdate,
    services: Services = Depends(get_services),
) -> ConversationResponse:
    return ConversationResponse(
        **services.conversations.update(conversation_id, payload)
    )


@router.delete(
    "/{conversation_id}",
    response_model=SuccessResponse,
    summary="Delete a conversation (never a long-term memory)",
)
def delete_conversation(
    conversation_id: str, services: Services = Depends(get_services)
) -> SuccessResponse:
    result = services.conversations.delete(conversation_id)
    return SuccessResponse(message=result["message"], id=result["id"])


@router.get(
    "/{conversation_id}/messages",
    response_model=ConversationHistoryResponse,
    summary="Chronological conversation messages with live proposals",
)
def conversation_messages(
    conversation_id: str,
    pagination: Pagination = Depends(pagination_params),
    services: Services = Depends(get_services),
) -> ConversationHistoryResponse:
    result = services.conversations.history(
        conversation_id, page=pagination.page, limit=pagination.limit
    )
    return ConversationHistoryResponse(**result)


@router.get(
    "/{conversation_id}/proposals",
    response_model=list[MemoryProposalResponse],
    summary="Memory proposals raised in a conversation",
)
def conversation_proposals(
    conversation_id: str, services: Services = Depends(get_services)
) -> list[MemoryProposalResponse]:
    services.conversations.get(conversation_id)
    return [
        MemoryProposalResponse(**item)
        for item in services.proposals.list_for_conversation(conversation_id)
    ]
