import type { CandidateEdits } from "../types/candidate";
import type {
  DecisionType,
  ReasoningAnalysis,
  ReasoningResolution,
  ReasoningReviewPage,
} from "../types/reasoning";
import { http } from "./api";
import { refreshWorkspace } from "./workspaceService";

/** Analyse a candidate; this never creates or modifies a memory. */
export async function analyzeCandidate(
  candidateId: string,
  edits: CandidateEdits = {},
): Promise<ReasoningAnalysis> {
  return http<ReasoningAnalysis>(
    `/api/reasoning/analyze/${encodeURIComponent(candidateId)}`,
    { method: "POST", body: JSON.stringify(edits) },
  );
}

export async function getReasoning(
  candidateId: string,
): Promise<ReasoningAnalysis> {
  return http<ReasoningAnalysis>(
    `/api/reasoning/${encodeURIComponent(candidateId)}`,
  );
}

export async function resolveCandidate(
  candidateId: string,
  decision?: DecisionType,
  note?: string,
): Promise<ReasoningResolution> {
  const result = await http<ReasoningResolution>(
    `/api/reasoning/resolve/${encodeURIComponent(candidateId)}`,
    {
      method: "POST",
      body: JSON.stringify({ decision, note }),
    },
  );
  await refreshWorkspace();
  return result;
}

export async function confirmCandidate(
  candidateId: string,
  decision?: DecisionType,
  note?: string,
): Promise<ReasoningResolution> {
  const result = await http<ReasoningResolution>(
    `/api/reasoning/${encodeURIComponent(candidateId)}/confirm`,
    {
      method: "POST",
      body: JSON.stringify({ decision, note }),
    },
  );
  await refreshWorkspace();
  return result;
}

export async function clarifyCandidate(
  candidateId: string,
  clarification: string,
): Promise<ReasoningAnalysis> {
  return http<ReasoningAnalysis>(
    `/api/reasoning/${encodeURIComponent(candidateId)}/clarify`,
    {
      method: "POST",
      body: JSON.stringify({ clarification }),
    },
  );
}

export async function getReviewQueue(): Promise<ReasoningReviewPage> {
  return http<ReasoningReviewPage>("/api/reasoning/review?limit=100");
}
