import type {
  Citation,
  ConversationMessage,
  ConversationSummary,
  MemoryProposal,
} from "../types/chat";

export function makeConversation(
  overrides: Partial<ConversationSummary> = {},
): ConversationSummary {
  return {
    conversation_id: "conv_1",
    title: "Which university?",
    created_at: "2026-12-01T10:00:00Z",
    updated_at: "2026-12-01T10:00:00Z",
    last_message_at: "2026-12-01T10:00:00Z",
    message_count: 2,
    status: "active",
    last_message_preview: "Gitam University",
    ...overrides,
  };
}

export function makeProposal(overrides: Partial<MemoryProposal> = {}): MemoryProposal {
  return {
    proposal_id: "prop_1",
    conversation_id: "conv_1",
    kind: "add",
    status: "pending",
    proposed: {
      subject: "User",
      attribute: "Programming Language",
      value: "Rust",
      category: "Skills",
      context: "learning",
      confidence: 0.9,
      temporal: { valid_from: null, valid_to: null, temporal_expression: null },
    },
    existing: [],
    related: [],
    analysis: { decision: "COEXIST", confidence: 0.9, requires_review: false },
    conflict_type: "additional",
    decision: "COEXIST",
    explanation: null,
    requires_review: false,
    requires_confirmation: false,
    target_memory: null,
    candidate_id: "CAND-1",
    memory_id: null,
    created_at: "2026-12-01T10:00:00Z",
    updated_at: "2026-12-01T10:00:00Z",
    resolved_at: null,
    message: null,
    ...overrides,
  };
}

export function makeCitation(overrides: Partial<Citation> = {}): Citation {
  return {
    memory_id: "mem_02K4F91",
    subject: "User",
    category: "Personal",
    attribute: "Location",
    value: "Berlin, Germany",
    status: "current",
    validity: {
      valid_from: "2026-09-01T00:00:00Z",
      valid_to: null,
      is_current: true,
      is_historical: false,
      known: true,
    },
    source_text: "I live in Berlin.",
    snippet: "Personal · Location: Berlin, Germany",
    ...overrides,
  };
}

export function makeMessage(
  overrides: Partial<ConversationMessage> = {},
): ConversationMessage {
  return {
    message_id: "msg_1",
    conversation_id: "conv_1",
    role: "assistant",
    content: "Your stored memory indicates you live in Berlin.",
    created_at: "2026-12-01T10:00:00Z",
    response_status: "ok",
    intent: "ASK_MEMORY",
    citations: [],
    memory_proposals: [],
    metadata: {},
    ...overrides,
  };
}
