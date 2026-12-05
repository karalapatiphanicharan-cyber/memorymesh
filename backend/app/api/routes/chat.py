"""Conversational turns and controlled memory-proposal actions (Phase 7)."""

from fastapi import APIRouter, Depends

from app.api.dependencies import Services, get_services
from app.schemas.chat import (
    ChatMessageRequest,
    ChatTurnResponse,
    MemoryProposalResponse,
    ProposalActionResponse,
    ProposalApproveRequest,
    ProposalRejectRequest,
    ProposalUpdateRequest,
)
from app.schemas.conversation import ConversationHistoryResponse
from app.utils.pagination import Pagination, pagination_params

router = APIRouter(prefix="/chat", tags=["chat"])


# Proposal routes are declared before the generic conversation routes so the
# literal "proposals" segment always wins.
@router.get(
    "/proposals/{proposal_id}",
    response_model=MemoryProposalResponse,
    summary="Read one memory proposal",
)
def get_proposal(
    proposal_id: str, services: Services = Depends(get_services)
) -> MemoryProposalResponse:
    return MemoryProposalResponse(**services.proposals.get(proposal_id))


@router.patch(
    "/proposals/{proposal_id}",
    response_model=MemoryProposalResponse,
    summary="Edit a proposal and re-run Phase 5 analysis",
)
def update_proposal(
    proposal_id: str,
    payload: ProposalUpdateRequest,
    services: Services = Depends(get_services),
) -> MemoryProposalResponse:
    return MemoryProposalResponse(
        **services.proposals.update(proposal_id, payload)
    )


@router.post(
    "/proposals/{proposal_id}/approve",
    response_model=ProposalActionResponse,
    summary="Approve and apply a memory proposal",
)
def approve_proposal(
    proposal_id: str,
    payload: ProposalApproveRequest | None = None,
    services: Services = Depends(get_services),
) -> ProposalActionResponse:
    return ProposalActionResponse(
        **services.proposals.approve(proposal_id, payload)
    )


@router.post(
    "/proposals/{proposal_id}/reject",
    response_model=ProposalActionResponse,
    summary="Reject a memory proposal without creating a memory",
)
def reject_proposal(
    proposal_id: str,
    payload: ProposalRejectRequest | None = None,
    services: Services = Depends(get_services),
) -> ProposalActionResponse:
    return ProposalActionResponse(
        **services.proposals.reject(proposal_id, payload)
    )


@router.post(
    "/{conversation_id}/message",
    response_model=ChatTurnResponse,
    summary="Send one conversational turn",
)
def send_message(
    conversation_id: str,
    payload: ChatMessageRequest,
    services: Services = Depends(get_services),
) -> ChatTurnResponse:
    return ChatTurnResponse(
        **services.chat.handle(conversation_id, payload)
    )


@router.get(
    "/{conversation_id}/history",
    response_model=ConversationHistoryResponse,
    summary="Conversation history with citations and live proposals",
)
def chat_history(
    conversation_id: str,
    pagination: Pagination = Depends(pagination_params),
    services: Services = Depends(get_services),
) -> ConversationHistoryResponse:
    result = services.conversations.history(
        conversation_id, page=pagination.page, limit=pagination.limit
    )
    return ConversationHistoryResponse(**result)
