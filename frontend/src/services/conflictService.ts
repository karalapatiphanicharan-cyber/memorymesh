import type { ConflictDecision, MemoryConflict } from "../types/conflict";
import { http } from "./api";
import { refreshWorkspace, type Page } from "./workspaceService";

export interface ConflictStats {
  total: number;
  pending: number;
  resolved: number;
  disputed: number;
  rejected: number;
}

export interface ConflictResolutionResult {
  conflict: MemoryConflict;
  action: ConflictDecision;
  message: string;
}

export async function getConflicts(): Promise<MemoryConflict[]> {
  const page = await http<Page<MemoryConflict>>("/api/conflicts?limit=100");
  return page.items;
}

export function getConflictStats(conflicts: MemoryConflict[]): ConflictStats {
  return {
    total: conflicts.length,
    pending: conflicts.filter((conflict) => conflict.status === "pending").length,
    resolved: conflicts.filter((conflict) => conflict.status === "resolved").length,
    disputed: conflicts.filter((conflict) => conflict.status === "disputed").length,
    rejected: conflicts.filter((conflict) => conflict.status === "rejected").length,
  };
}

interface ApiResolutionResponse {
  conflict: MemoryConflict;
  message: string;
  affected_memory_ids: string[];
}

/**
 * Reviewer decisions map onto the backend commands:
 * REPLACE / MODIFY / COEXIST are resolutions, REJECT and DISPUTE are their own
 * review outcomes.
 */
export async function resolveConflict(
  conflictId: string,
  decision: ConflictDecision,
): Promise<ConflictResolutionResult> {
  const body =
    decision === "DISPUTE"
      ? { action: "dispute" }
      : decision === "REJECT"
        ? { action: "reject" }
        : { action: "resolve", resolution: decision };

  const response = await http<ApiResolutionResponse>(
    `/api/conflicts/${encodeURIComponent(conflictId)}`,
    { method: "PATCH", body: JSON.stringify(body) },
  );

  await refreshWorkspace();

  return {
    conflict: response.conflict,
    action: decision,
    message: response.message,
  };
}
