import type { MemoryCategory, MemoryStatus } from "./memory";

export type IntentType =
  | "ASK_MEMORY"
  | "ADD_MEMORY"
  | "UPDATE_MEMORY"
  | "DELETE_MEMORY"
  | "GENERAL_CONVERSATION"
  | "CLARIFICATION"
  | "UNKNOWN";

export type ProposalKind = "add" | "update" | "delete";
export type ProposalStatus = "pending" | "duplicate" | "approved" | "rejected";
export type DecisionType = "REPLACE" | "MODIFY" | "COEXIST" | "REJECT";
export type AnswerSource = "ollama" | "retrieval_fallback" | "no_evidence" | "not_applicable";

export interface Citation {
  memory_id: string;
  subject?: string | null;
  category?: MemoryCategory | string | null;
  attribute?: string | null;
  value?: string | null;
  status?: MemoryStatus | string | null;
  validity?: {
    valid_from?: string | null;
    valid_to?: string | null;
    is_current?: boolean;
    is_historical?: boolean;
    known?: boolean;
  };
  source_text?: string | null;
  snippet?: string | null;
}

export interface ProposedMemory {
  subject: string;
  attribute: string;
  value: string;
  category: MemoryCategory;
  context: string;
  confidence: number;
  temporal?: {
    valid_from?: string | null;
    valid_to?: string | null;
    temporal_expression?: string | null;
  };
}

export interface ExistingMemorySummary {
  memory_id: string;
  subject?: string | null;
  attribute?: string | null;
  value?: string | null;
  category?: string | null;
  status?: string | null;
  valid_from?: string | null;
  valid_to?: string | null;
}

export interface ProposalAnalysis {
  decision?: DecisionType | null;
  confidence?: number | null;
  requires_review?: boolean;
  explanation?: string | null;
  conflict_type?: string | null;
  matched_memories?: ExistingMemorySummary[];
  matched_memory_ids?: string[];
  temporal?: Record<string, unknown>;
  review_questions?: string[];
}

export interface MemoryProposal {
  proposal_id: string;
  conversation_id: string;
  kind: ProposalKind;
  status: ProposalStatus;
  proposed?: ProposedMemory | null;
  existing: ExistingMemorySummary[];
  related: ExistingMemorySummary[];
  analysis: ProposalAnalysis;
  conflict_type?: string | null;
  decision?: DecisionType | null;
  explanation?: string | null;
  requires_review: boolean;
  requires_confirmation: boolean;
  target_memory?: ExistingMemorySummary | null;
  candidate_id?: string | null;
  memory_id?: string | null;
  created_at: string;
  updated_at: string;
  resolved_at?: string | null;
  message?: string | null;
}

export interface ConversationSummary {
  conversation_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  last_message_at?: string | null;
  message_count: number;
  status: "active" | "archived";
  metadata?: Record<string, unknown>;
  last_message_preview?: string | null;
}

export interface ConversationMessage {
  message_id: string;
  conversation_id: string;
  role: "user" | "assistant" | "system";
  content: string;
  created_at: string;
  response_status: string;
  intent?: IntentType | string | null;
  citations: Citation[];
  memory_proposals: MemoryProposal[];
  metadata?: Record<string, unknown>;
}

export interface ChatTurnResponse {
  conversation_id: string;
  message_id: string;
  user_message_id: string;
  response: string;
  intent: IntentType;
  citations: Citation[];
  memory_proposals: MemoryProposal[];
  requires_confirmation: boolean;
  requires_clarification: boolean;
  clarification_question?: string | null;
  answer_source: AnswerSource;
  temporal_mode?: string | null;
  deduplicated: boolean;
}

export interface ConversationPage {
  items: ConversationSummary[];
  total: number;
  page: number;
  limit: number;
  pages: number;
}

export interface ConversationHistory {
  conversation: ConversationSummary;
  items: ConversationMessage[];
  total: number;
  page: number;
  limit: number;
  pages: number;
}

export interface ProposalActionResponse {
  proposal: MemoryProposal;
  message: string;
  memory_id?: string | null;
  affected_memory_ids: string[];
  conflict_ids: string[];
}

export interface ProposalEdits {
  subject?: string;
  attribute?: string;
  value?: string;
  category?: MemoryCategory;
  context?: string;
  confidence?: number;
}
