import type { Memory } from "./memory";
import type { MemoryCandidate, Page } from "./candidate";

export type DecisionType = "REPLACE" | "MODIFY" | "COEXIST" | "REJECT";
export type ReviewStatus =
  | "not_analyzed"
  | "auto_ready"
  | "needs_review"
  | "resolved"
  | "rejected"
  | "failed";
export type ResolutionStatus =
  | "unresolved"
  | "applying"
  | "resolved"
  | "rejected"
  | "failed";

export interface MatchedMemory {
  memory_id: string;
  subject: string;
  attribute: string;
  value: string;
  category: string;
  context: string;
  source: string;
  status: string;
  valid_from: string | null;
  valid_to: string | null;
  score: number;
  reasons: string[];
}

export interface TemporalAnalysis {
  relation: string;
  sufficient: boolean;
  expression: string | null;
  new_valid_from: string | null;
  new_valid_to: string | null;
  old_valid_to: string | null;
  reasons: string[];
}

export interface ReasoningAnalysis {
  candidate_id: string;
  candidate: MemoryCandidate;
  decision: DecisionType;
  confidence: number;
  requires_review: boolean;
  review_status: ReviewStatus;
  resolution_status: ResolutionStatus;
  explanation: string;
  conflict_type: string;
  matched_memories: MatchedMemory[];
  matched_memory_ids: string[];
  affected_memory_ids: string[];
  temporal: TemporalAnalysis;
  factors: Record<string, unknown>;
  review_questions: string[];
  analyzed_at: string;
  resolved_at: string | null;
  memory_id: string | null;
  clarification: string | null;
}

export interface ReasoningResolution {
  analysis: ReasoningAnalysis;
  candidate: MemoryCandidate;
  memory: Memory | null;
  affected_memory_ids: string[];
  conflict_ids: string[];
  message: string;
}

export type ReasoningReviewPage = Page<ReasoningAnalysis>;

export const DECISION_LABELS: Record<DecisionType, string> = {
  REPLACE: "Replace old value",
  MODIFY: "Amend existing value",
  COEXIST: "Keep both values",
  REJECT: "Reject candidate",
};
