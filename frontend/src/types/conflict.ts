export type ConflictStatus = "pending" | "resolved" | "disputed" | "rejected";

export type ConflictAction = "REPLACE" | "COEXIST" | "REJECT" | "MODIFY";

/** Reviewer decisions. DISPUTE keeps the conflict open instead of resolving it. */
export type ConflictDecision = ConflictAction | "DISPUTE";

export interface MemoryConflict {
  conflict_id: string;
  old_memory_id: string;
  new_memory_id: string;
  conflict_type: string;
  status: ConflictStatus;
  explanation: string;
  suggested_action: string;
  /** Detector confidence for the suggested action, 0..1. */
  confidence: number;
  detected_at: string;
  resolved_at: string | null;
  /** Action the reviewer actually applied, once handled. */
  resolution: ConflictAction | null;
  reviewed_by: "system" | "reviewer" | null;
}

export const CONFLICT_STATUS_LABELS: Record<ConflictStatus, string> = {
  pending: "Pending review",
  resolved: "Resolved",
  disputed: "Disputed",
  rejected: "Rejected",
};
