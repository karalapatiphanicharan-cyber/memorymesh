import type {
  RelatedMemoryResponse,
  RetrievalAnswerRequest,
  RetrievalAnswerResponse,
  RetrievalSearchRequest,
  RetrievalSearchResponse,
} from "../types/retrieval";
import { http } from "./api";

/** Semantic search and evidence-backed answers from the local retrieval API. */
export async function searchMemories(
  request: RetrievalSearchRequest,
): Promise<RetrievalSearchResponse> {
  return http<RetrievalSearchResponse>("/api/retrieval/search", {
    method: "POST",
    body: JSON.stringify(request),
  });
}

export async function answerQuestion(
  request: RetrievalAnswerRequest,
): Promise<RetrievalAnswerResponse> {
  return http<RetrievalAnswerResponse>("/api/retrieval/answer", {
    method: "POST",
    body: JSON.stringify(request),
  });
}

export async function getRelatedMemories(
  memoryId: string,
  options: { limit?: number; includeSemantic?: boolean; threshold?: number } = {},
): Promise<RelatedMemoryResponse> {
  const params = new URLSearchParams();
  if (options.limit) params.set("limit", String(options.limit));
  if (options.includeSemantic === false) params.set("include_semantic", "false");
  if (options.threshold !== undefined) params.set("threshold", String(options.threshold));
  const suffix = params.toString() ? `?${params.toString()}` : "";
  return http<RelatedMemoryResponse>(
    `/api/memories/${encodeURIComponent(memoryId)}/related${suffix}`,
  );
}
