import type {
  ChatTurnResponse,
  ConversationHistory,
  ConversationPage,
  ConversationSummary,
  MemoryProposal,
  ProposalActionResponse,
  ProposalEdits,
} from "../types/chat";
import { http } from "./api";
import { refreshWorkspace } from "./workspaceService";

/** Conversation CRUD. Deleting a conversation never deletes a memory. */
export async function createConversation(title?: string): Promise<ConversationSummary> {
  return http<ConversationSummary>("/api/conversations", {
    method: "POST",
    body: JSON.stringify(title ? { title } : {}),
  });
}

export async function listConversations(limit = 50): Promise<ConversationSummary[]> {
  const page = await http<ConversationPage>(
    `/api/conversations?limit=${limit}&status=active`,
  );
  return page.items;
}

export async function getConversation(
  conversationId: string,
): Promise<ConversationSummary> {
  return http<ConversationSummary>(
    `/api/conversations/${encodeURIComponent(conversationId)}`,
  );
}

export async function renameConversation(
  conversationId: string,
  title: string,
): Promise<ConversationSummary> {
  return http<ConversationSummary>(
    `/api/conversations/${encodeURIComponent(conversationId)}`,
    { method: "PATCH", body: JSON.stringify({ title }) },
  );
}

export async function archiveConversation(
  conversationId: string,
): Promise<ConversationSummary> {
  return http<ConversationSummary>(
    `/api/conversations/${encodeURIComponent(conversationId)}`,
    { method: "PATCH", body: JSON.stringify({ status: "archived" }) },
  );
}

export async function deleteConversation(conversationId: string): Promise<void> {
  await http<{ success: boolean }>(
    `/api/conversations/${encodeURIComponent(conversationId)}`,
    { method: "DELETE" },
  );
}

export async function getHistory(
  conversationId: string,
  limit = 100,
): Promise<ConversationHistory> {
  return http<ConversationHistory>(
    `/api/chat/${encodeURIComponent(conversationId)}/history?limit=${limit}`,
  );
}

export async function getConversationProposals(
  conversationId: string,
): Promise<MemoryProposal[]> {
  return http<MemoryProposal[]>(
    `/api/conversations/${encodeURIComponent(conversationId)}/proposals`,
  );
}

export async function sendMessage(
  conversationId: string,
  message: string,
  clientMessageId: string,
): Promise<ChatTurnResponse> {
  return http<ChatTurnResponse>(
    `/api/chat/${encodeURIComponent(conversationId)}/message`,
    {
      method: "POST",
      body: JSON.stringify({
        message,
        client_message_id: clientMessageId,
        temporal_mode: "AUTO",
      }),
    },
  );
}

/** Approval applies the Phase 5 decision; it can create or change a memory. */
export async function approveProposal(
  proposalId: string,
  decision?: string,
): Promise<ProposalActionResponse> {
  const result = await http<ProposalActionResponse>(
    `/api/chat/proposals/${encodeURIComponent(proposalId)}/approve`,
    {
      method: "POST",
      body: JSON.stringify(decision ? { decision } : {}),
    },
  );
  await refreshWorkspace();
  return result;
}

export async function rejectProposal(
  proposalId: string,
  reason?: string,
): Promise<ProposalActionResponse> {
  return http<ProposalActionResponse>(
    `/api/chat/proposals/${encodeURIComponent(proposalId)}/reject`,
    {
      method: "POST",
      body: JSON.stringify(reason ? { reason } : {}),
    },
  );
}

export async function updateProposal(
  proposalId: string,
  edits: ProposalEdits,
): Promise<MemoryProposal> {
  return http<MemoryProposal>(
    `/api/chat/proposals/${encodeURIComponent(proposalId)}`,
    { method: "PATCH", body: JSON.stringify(edits) },
  );
}
