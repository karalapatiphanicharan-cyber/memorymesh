import { useCallback, useEffect, useState } from "react";
import { toErrorMessage } from "../services/api";
import * as extractionService from "../services/extractionService";
import * as reasoningService from "../services/reasoningService";
import type {
  CandidateApproval,
  CandidateEdits,
  ExtractionResponse,
  ExtractionStatus,
  MemoryCandidate,
  MemoryCandidate as Candidate,
} from "../types/candidate";
import type {
  DecisionType,
  ReasoningAnalysis,
  ReasoningResolution,
} from "../types/reasoning";

/** Read-only provider status for settings and status cards. */
export function useExtractionStatus(): ExtractionStatus | null {
  const [status, setStatus] = useState<ExtractionStatus | null>(null);

  useEffect(() => {
    let cancelled = false;
    extractionService
      .getExtractionStatus()
      .then((value) => {
        if (!cancelled) setStatus(value);
      })
      .catch(() => {
        /* Leave the card in its neutral state. */
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return status;
}

export interface UseExtractionResult {
  candidates: MemoryCandidate[];
  meta: ExtractionResponse | null;
  status: ExtractionStatus | null;
  isExtracting: boolean;
  busyCandidateId: string | null;
  error: string | null;
  extract: (text: string, sourceType?: string) => Promise<ExtractionResponse | null>;
  editCandidate: (candidateId: string, patch: CandidateEdits) => void;
  approveCandidate: (candidateId: string) => Promise<CandidateApproval | null>;
  analyzeCandidate: (candidateId: string) => Promise<ReasoningAnalysis | null>;
  confirmCandidate: (candidateId: string) => Promise<ReasoningResolution | null>;
  resolveCandidate: (
    candidateId: string,
    decision: DecisionType,
  ) => Promise<ReasoningResolution | null>;
  clarifyCandidate: (
    candidateId: string,
    clarification: string,
  ) => Promise<ReasoningAnalysis | null>;
  rejectCandidate: (candidateId: string, reason?: string) => Promise<boolean>;
  clear: () => void;
}

/**
 * Owns one extraction turn: candidates returned by the backend, reviewer edits
 * and the per-candidate review state. Approval calls the API first and only
 * reports success after the memory exists.
 */
export function useExtraction(): UseExtractionResult {
  const [candidates, setCandidates] = useState<MemoryCandidate[]>([]);
  const [meta, setMeta] = useState<ExtractionResponse | null>(null);
  const [status, setStatus] = useState<ExtractionStatus | null>(null);
  const [isExtracting, setIsExtracting] = useState(false);
  const [busyCandidateId, setBusyCandidateId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    extractionService
      .getExtractionStatus()
      .then((value) => {
        if (!cancelled) setStatus(value);
      })
      .catch(() => {
        /* The status card falls back to a neutral label. */
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const extract = useCallback(async (text: string, sourceType = "user_input") => {
    const trimmed = text.trim();
    if (!trimmed) return null;

    setIsExtracting(true);
    setError(null);
    setCandidates([]);
    setMeta(null);
    try {
      const response = await extractionService.extract(trimmed, sourceType);
      setMeta(response);
      setCandidates(response.candidates);
      return response;
    } catch (cause) {
      setError(toErrorMessage(cause));
      return null;
    } finally {
      setIsExtracting(false);
    }
  }, []);

  const editCandidate = useCallback((candidateId: string, patch: CandidateEdits) => {
    setCandidates((current) =>
      current.map((candidate) =>
        candidate.candidate_id === candidateId ? { ...candidate, ...patch } : candidate,
      ),
    );
  }, []);

  const approveCandidate = useCallback(
    async (candidateId: string) => {
      const candidate = candidates.find((item) => item.candidate_id === candidateId);
      if (!candidate) return null;

      setBusyCandidateId(candidateId);
      setError(null);
      try {
        const approval = await extractionService.approveCandidate(candidateId, {
          subject: candidate.subject,
          attribute: candidate.attribute,
          value: candidate.value,
          category: candidate.category,
          context: candidate.context,
          confidence: candidate.confidence,
          temporal: candidate.temporal,
        });
        setCandidates((current) =>
          current.map((item) =>
            item.candidate_id === candidateId ? approval.candidate : item,
          ),
        );
        return approval;
      } catch (cause) {
        setError(toErrorMessage(cause));
        return null;
      } finally {
        setBusyCandidateId(null);
      }
    },
    [candidates],
  );

  const analyzeCandidate = useCallback(
    async (candidateId: string) => {
      const candidate = candidates.find((item) => item.candidate_id === candidateId);
      if (!candidate) return null;
      setBusyCandidateId(candidateId);
      setError(null);
      try {
        const analysis = await reasoningService.analyzeCandidate(candidateId, {
          subject: candidate.subject,
          attribute: candidate.attribute,
          value: candidate.value,
          category: candidate.category,
          context: candidate.context,
          confidence: candidate.confidence,
          temporal: candidate.temporal,
        });
        setCandidates((current) =>
          current.map((item) =>
            item.candidate_id === candidateId ? analysis.candidate : item,
          ),
        );
        return analysis;
      } catch (cause) {
        setError(toErrorMessage(cause));
        return null;
      } finally {
        setBusyCandidateId(null);
      }
    },
    [candidates],
  );

  const applyResolution = useCallback(
    async (
      candidateId: string,
      request: () => Promise<ReasoningResolution>,
    ): Promise<ReasoningResolution | null> => {
      setBusyCandidateId(candidateId);
      setError(null);
      try {
        const resolution = await request();
        setCandidates((current) =>
          current.map((item) =>
            item.candidate_id === candidateId ? resolution.candidate : item,
          ),
        );
        return resolution;
      } catch (cause) {
        setError(toErrorMessage(cause));
        return null;
      } finally {
        setBusyCandidateId(null);
      }
    },
    [],
  );

  const confirmCandidate = useCallback(
    (candidateId: string) =>
      applyResolution(candidateId, () =>
        reasoningService.confirmCandidate(candidateId),
      ),
    [applyResolution],
  );

  const resolveCandidate = useCallback(
    (candidateId: string, decision: DecisionType) =>
      applyResolution(candidateId, () =>
        reasoningService.resolveCandidate(candidateId, decision),
      ),
    [applyResolution],
  );

  const clarifyCandidate = useCallback(
    async (candidateId: string, clarification: string) => {
      setBusyCandidateId(candidateId);
      setError(null);
      try {
        const analysis = await reasoningService.clarifyCandidate(
          candidateId,
          clarification,
        );
        setCandidates((current) =>
          current.map((item) =>
            item.candidate_id === candidateId ? analysis.candidate : item,
          ),
        );
        return analysis;
      } catch (cause) {
        setError(toErrorMessage(cause));
        return null;
      } finally {
        setBusyCandidateId(null);
      }
    },
    [],
  );

  const rejectCandidate = useCallback(async (candidateId: string, reason?: string) => {
    setBusyCandidateId(candidateId);
    setError(null);
    try {
      const rejected: Candidate = await extractionService.rejectCandidate(
        candidateId,
        reason,
      );
      setCandidates((current) =>
        current.map((item) => (item.candidate_id === candidateId ? rejected : item)),
      );
      return true;
    } catch (cause) {
      setError(toErrorMessage(cause));
      return false;
    } finally {
      setBusyCandidateId(null);
    }
  }, []);

  const clear = useCallback(() => {
    setCandidates([]);
    setMeta(null);
    setError(null);
  }, []);

  return {
    candidates,
    meta,
    status,
    isExtracting,
    busyCandidateId,
    error,
    extract,
    editCandidate,
    approveCandidate,
    analyzeCandidate,
    confirmCandidate,
    resolveCandidate,
    clarifyCandidate,
    rejectCandidate,
    clear,
  };
}
