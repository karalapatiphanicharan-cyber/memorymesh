import type { GraphResponse } from "../types/api";
import type { MemoryCategory, MemoryStatus } from "../types/memory";
import type { RelationType } from "../types/relation";
import { http } from "./api";

export interface GraphQuery {
  category?: MemoryCategory | "all";
  status?: MemoryStatus | "all";
  relationType?: RelationType | "all";
  includeSemantic?: boolean;
  semanticThreshold?: number;
}

/** Projection computed by the backend from stored memories and relationships. */
export async function getMemoryGraph(query: GraphQuery = {}): Promise<GraphResponse> {
  const params = new URLSearchParams();
  if (query.category && query.category !== "all") params.set("category", query.category);
  if (query.status && query.status !== "all") params.set("status", query.status);
  if (query.relationType && query.relationType !== "all") {
    params.set("relation_type", query.relationType);
  }
  if (query.includeSemantic) {
    params.set("include_semantic", "true");
    if (query.semanticThreshold !== undefined) {
      params.set("semantic_threshold", String(query.semanticThreshold));
    }
  }
  const suffix = params.toString() ? `?${params.toString()}` : "";
  return http<GraphResponse>(`/api/graph${suffix}`);
}
