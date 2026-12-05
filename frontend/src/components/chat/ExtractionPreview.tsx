import { AlertTriangle, Loader2, SearchX, ShieldCheck, Sparkles } from "lucide-react";
import type {
  CandidateEdits,
  ExtractionResponse,
  MemoryCandidate,
} from "../../types/candidate";
import type { DecisionType } from "../../types/reasoning";
import { MemoryCandidateCard } from "./MemoryCandidateCard";

interface ExtractionPreviewProps {
  candidates: MemoryCandidate[];
  meta: ExtractionResponse | null;
  isExtracting: boolean;
  error: string | null;
  busyCandidateId: string | null;
  onEdit: (candidateId: string, patch: CandidateEdits) => void;
  onAnalyze: (candidateId: string) => void;
  onConfirm: (candidateId: string) => void;
  onResolve: (candidateId: string, decision: DecisionType) => void;
  onClarify: (candidateId: string, clarification: string) => void;
  onReject: (candidateId: string) => void;
}

/** Only surface messages a reviewer can act on, not raw model diagnostics. */
function reviewerWarnings(meta: ExtractionResponse | null): string[] {
  if (!meta) return [];
  return meta.warnings.filter((warning) =>
    /ollama|model|fallback|timed out|not installed|not reachable/i.test(warning),
  );
}

export function ExtractionPreview({
  candidates,
  meta,
  isExtracting,
  error,
  busyCandidateId,
  onEdit,
  onAnalyze,
  onConfirm,
  onResolve,
  onClarify,
  onReject,
}: ExtractionPreviewProps) {
  if (!isExtracting && !meta && !error) return null;

  const warnings = reviewerWarnings(meta);
  const empty = Boolean(meta) && candidates.length === 0 && !isExtracting;

  return (
    <section className="rounded-md border border-line bg-sidebar p-3" aria-live="polite">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5">
          <Sparkles className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
          <span className="text-[10px] font-medium uppercase tracking-[0.1em] text-faint">
            Extraction preview
          </span>
        </div>
        {meta && (
          <div className="flex items-center gap-1.5">
            <span className="rounded border border-line bg-card px-1.5 py-0.5 text-[10px] text-muted">
              {meta.extraction_method === "ollama" ? "local model" : "rule fallback"}
            </span>
            <span className="font-mono text-[10px] text-faint">
              {meta.candidate_count} {meta.candidate_count === 1 ? "candidate" : "candidates"}
            </span>
          </div>
        )}
      </div>

      {isExtracting && (
        <p className="mt-2.5 flex items-center gap-2 text-[12px] text-muted">
          <Loader2 className="h-3.5 w-3.5 animate-spin text-accent" aria-hidden="true" />
          Extracting facts, grounding them in your message and validating the candidates…
        </p>
      )}

      {error && (
        <p
          role="alert"
          className="mt-2.5 flex items-start gap-2 rounded border border-danger-soft bg-danger-soft px-2.5 py-2 text-[12px] text-danger"
        >
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>{error}</span>
        </p>
      )}

      {warnings.length > 0 && (
        <ul className="mt-2.5 space-y-1 rounded border border-warning-soft bg-warning-soft px-2.5 py-2">
          {warnings.slice(0, 3).map((warning) => (
            <li key={warning} className="flex items-start gap-1.5 text-[11px] leading-4 text-warning">
              <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0" aria-hidden="true" />
              {warning}
            </li>
          ))}
        </ul>
      )}

      {empty && (
        <div className="mt-2.5 flex items-start gap-2 rounded border border-line bg-card px-2.5 py-2.5">
          <SearchX className="mt-0.5 h-4 w-4 shrink-0 text-faint" aria-hidden="true" />
          <div>
            <p className="text-[12px] font-medium text-ink">No facts found</p>
            <p className="mt-0.5 text-[11px] leading-5 text-muted">
              {meta?.message ??
                "Nothing in that message matched a supported fact. Try a direct statement about a skill, job, location, project, preference or goal."}
            </p>
          </div>
        </div>
      )}

      {candidates.length > 0 && (
        <ul className="mt-2.5 space-y-2">
          {candidates.map((candidate) => (
            <MemoryCandidateCard
              key={candidate.candidate_id}
              candidate={candidate}
              busy={busyCandidateId === candidate.candidate_id}
              onEdit={onEdit}
              onAnalyze={onAnalyze}
              onConfirm={onConfirm}
              onResolve={onResolve}
              onClarify={onClarify}
              onReject={onReject}
            />
          ))}
        </ul>
      )}

      {candidates.length > 0 && (
        <p className="mt-2.5 flex items-start gap-1.5 border-t border-line pt-2 text-[10px] leading-4 text-faint">
          <ShieldCheck className="mt-px h-3 w-3 shrink-0" aria-hidden="true" />
          Nothing is stored until you apply a decision. Analysis compares the candidate with
          existing memories; REPLACE/MODIFY keep history, COEXIST keeps both, and REJECT
          leaves the candidate for audit.
        </p>
      )}
    </section>
  );
}
