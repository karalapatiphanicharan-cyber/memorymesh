import type {
  CandidateApproval,
  CandidateEdits,
  ExtractionResponse,
  ExtractionStatus,
  MemoryCandidate,
  Page,
} from "../types/candidate";
import { http } from "./api";
import { refreshWorkspace } from "./workspaceService";

/**
 * `/process` extracts and persists candidates as `pending_review`. Nothing is
 * promoted to a memory until the reviewer calls `approveCandidate`.
 */
export async function extract(
  text: string,
  sourceType = "user_input",
): Promise<ExtractionResponse> {
  return http<ExtractionResponse>("/api/extraction/process", {
    method: "POST",
    body: JSON.stringify({ text, source_type: sourceType }),
  });
}

export async function getExtractionStatus(): Promise<ExtractionStatus> {
  return http<ExtractionStatus>("/api/extraction/status");
}

export async function getCandidates(
  status: MemoryCandidate["status"] | "all" = "pending_review",
): Promise<MemoryCandidate[]> {
  const query = new URLSearchParams({ limit: "100" });
  if (status !== "all") query.set("status", status);
  const page = await http<Page<MemoryCandidate>>(`/api/candidates?${query.toString()}`);
  return page.items;
}

export async function approveCandidate(
  candidateId: string,
  edits: CandidateEdits = {},
): Promise<CandidateApproval> {
  const result = await http<CandidateApproval>(
    `/api/candidates/${encodeURIComponent(candidateId)}/approve`,
    { method: "POST", body: JSON.stringify(edits) },
  );
  // Dashboard, explorer, timeline and graph all read the refreshed snapshot.
  await refreshWorkspace();
  return result;
}

export async function rejectCandidate(
  candidateId: string,
  reason?: string,
): Promise<MemoryCandidate> {
  return http<MemoryCandidate>(
    `/api/candidates/${encodeURIComponent(candidateId)}/reject`,
    {
      method: "POST",
      body: JSON.stringify(reason ? { reason } : {}),
    },
  );
}
