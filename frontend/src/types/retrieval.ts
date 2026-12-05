import type { MemoryCategory, MemoryStatus } from "./memory";

export type TemporalMode = "CURRENT" | "HISTORICAL" | "ALL" | "AUTO";

export interface RetrievalValidity {
  valid_from: string | null;
  valid_to: string | null;
  is_current: boolean;
  is_historical: boolean;
  known: boolean;
  status?: string | null;
}

export interface RetrievalSource {
  source?: string | null;
  source_id?: string | null;
  source_type?: string | null;
  reference?: string | null;
  source_text?: string | null;
}

export interface RetrievalResult {
  memory_id: string;
  subject?: string | null;
  category?: string | null;
  attribute?: string | null;
  value?: string | null;
  context?: string;
  status?: MemoryStatus | string | null;
  confidence?: number | null;
  validity: RetrievalValidity;
  source: RetrievalSource;
  similarity_score: number;
  ranking_score: number;
  factors?: Record<string, unknown>;
}

export interface RetrievalSearchRequest {
  query: string;
  top_k?: number;
  category?: MemoryCategory | null;
  status?: MemoryStatus | null;
  temporal_mode?: TemporalMode;
  min_similarity?: number;
  date_from?: string | null;
  date_to?: string | null;
  include_archived?: boolean;
}

export interface RetrievalInterpretation {
  temporal_mode?: TemporalMode;
  category_hint?: string | null;
  ambiguous_temporal_query?: boolean;
  notes?: string[];
  top_k?: number;
  similarity_threshold?: number;
  candidates_considered?: number;
}

export interface RetrievalSearchResponse {
  query: string;
  results: RetrievalResult[];
  total: number;
  temporal_mode: TemporalMode;
  interpretation: RetrievalInterpretation;
  embedding_model: string;
  embedding_dimension?: number | null;
  threshold: number;
}

export interface RetrievalAnswerRequest extends Omit<RetrievalSearchRequest, "query"> {
  question: string;
  use_llm?: boolean;
}

export type AnswerSource = "ollama" | "retrieval_fallback" | "no_evidence";

export interface RetrievalAnswerResponse {
  question: string;
  answer: string;
  answer_source: AnswerSource;
  evidence: RetrievalResult[];
  confidence_note: string;
  memory_ids: string[];
  embedding_model: string;
  temporal_mode: TemporalMode;
}

export interface RelatedMemoryItem {
  memory_id: string;
  subject?: string | null;
  attribute?: string | null;
  value?: string | null;
  category?: string | null;
  status?: string | null;
  confidence?: number | null;
  valid_from?: string | null;
  valid_to?: string | null;
  relation_type: string;
  suggested: boolean;
  similarity_score?: number | null;
}

export interface RelatedMemoryResponse {
  memory_id: string;
  related: RelatedMemoryItem[];
  total: number;
  threshold: number;
  semantic_enabled: boolean;
}
