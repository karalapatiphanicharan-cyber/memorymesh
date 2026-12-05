import type { MemoryCategory, Memory } from "./memory";
import type {
  DecisionType,
  MatchedMemory,
  ResolutionStatus,
  ReviewStatus,
  TemporalAnalysis,
} from "./reasoning";

export type CandidateStatus = "pending_review" | "approved" | "rejected";
export type ExtractionMethod = "ollama" | "rules";
export type ExtractionProvider = "auto" | "ollama" | "rules";

export interface CandidateTemporal {
  valid_from: string | null;
  valid_to: string | null;
  temporal_expression: string | null;
}

export interface MemoryCandidate {
  candidate_id: string;
  subject: string;
  attribute: string;
  value: string;
  category: MemoryCategory;
  context: string;
  source_text: string;
  source_type: string;
  confidence: number;
  extraction_method: ExtractionMethod;
  temporal: CandidateTemporal;
  status: CandidateStatus;
  created_at: string;
  reviewed_at: string | null;
  memory_id: string | null;
  rejection_reason: string | null;
  decision_type: DecisionType | null;
  decision_explanation: string | null;
  decision_confidence: number | null;
  requires_review: boolean;
  review_status: ReviewStatus;
  resolution_status: ResolutionStatus;
  resolved_at: string | null;
  analysis_at: string | null;
  matched_memory_ids: string[];
  affected_memory_ids: string[];
  matched_memories: MatchedMemory[];
  reasoning_factors: Record<string, unknown>;
  temporal_analysis: TemporalAnalysis | null;
  review_questions: string[];
  clarification: string | null;
}

export interface CandidateEdits {
  subject?: string;
  attribute?: string;
  value?: string;
  category?: MemoryCategory;
  context?: string;
  confidence?: number;
  temporal?: CandidateTemporal;
}

export interface ExtractionResponse {
  success: boolean;
  extraction_method: ExtractionMethod;
  provider: ExtractionProvider;
  model: string | null;
  fallback_used: boolean;
  candidate_count: number;
  candidates: MemoryCandidate[];
  warnings: string[];
  insufficient: boolean;
  message: string | null;
}

export interface ExtractionStatus {
  provider: ExtractionProvider;
  active_provider: ExtractionMethod;
  model: string;
  ollama_available: boolean;
  model_available: boolean;
  fallback_available: boolean;
  timeout_seconds: number;
  models: string[];
  message: string;
}

export interface CandidateApproval {
  candidate: MemoryCandidate;
  memory: Memory;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  limit: number;
  pages: number;
}
