import { Check, GitCompare, Loader2, ShieldCheck, X } from "lucide-react";
import { useState } from "react";
import type { CandidateEdits, MemoryCandidate } from "../../types/candidate";
import type { MemoryCategory } from "../../types/memory";
import { MEMORY_CATEGORIES } from "../../types/memory";
import type { DecisionType } from "../../types/reasoning";
import { confidenceTone } from "../../utils/memoryUtils";
import { classNames, formatConfidence } from "../../utils/formatters";
import { Button } from "../common/Button";
import { ReasoningDecisionPanel } from "./ReasoningDecisionPanel";

interface MemoryCandidateCardProps {
  candidate: MemoryCandidate;
  busy: boolean;
  onEdit: (candidateId: string, patch: CandidateEdits) => void;
  onAnalyze: (candidateId: string) => void;
  onConfirm: (candidateId: string) => void;
  onResolve: (candidateId: string, decision: DecisionType) => void;
  onClarify: (candidateId: string, clarification: string) => void;
  onReject: (candidateId: string) => void;
}

const INPUT_CLASS =
  "h-8 w-full rounded border border-line bg-surface px-2 text-[12px] text-ink placeholder:text-faint transition-colors hover:border-line-strong focus:border-line-strong focus:outline-none focus:ring-1 focus:ring-accent disabled:opacity-70";

function StatusBadge({ candidate }: { candidate: MemoryCandidate }) {
  if (candidate.status === "approved") {
    return (
      <span className="rounded-full border border-success-soft bg-success-soft px-2 py-0.5 text-[10px] text-success">
        Approved
      </span>
    );
  }
  if (candidate.status === "rejected") {
    return (
      <span className="rounded-full border border-line bg-surface px-2 py-0.5 text-[10px] text-faint">
        Rejected
      </span>
    );
  }
  if (candidate.requires_review) {
    return (
      <span className="rounded-full border border-warning-soft bg-warning-soft px-2 py-0.5 text-[10px] text-warning">
        Needs review
      </span>
    );
  }
  if (candidate.decision_type) {
    return (
      <span className="rounded-full border border-success-soft bg-success-soft px-2 py-0.5 text-[10px] text-success">
        Decision ready
      </span>
    );
  }
  return (
    <span className="rounded-full border border-warning-soft bg-warning-soft px-2 py-0.5 text-[10px] text-warning">
      Pending review
    </span>
  );
}

export function MemoryCandidateCard({
  candidate,
  busy,
  onEdit,
  onAnalyze,
  onConfirm,
  onResolve,
  onClarify,
  onReject,
}: MemoryCandidateCardProps) {
  const [confirmingReject, setConfirmingReject] = useState(false);
  const editable =
    candidate.status === "pending_review" && !candidate.decision_type && !busy;

  return (
    <li className="rounded-md border border-line bg-card p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex min-w-0 items-center gap-2">
          <span className="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden="true" />
          <span className="truncate font-mono text-[10px] text-faint">
            {candidate.candidate_id}
          </span>
          <span className="rounded border border-line bg-surface px-1.5 py-0.5 text-[10px] text-muted">
            {candidate.extraction_method === "ollama" ? "local model" : "rule fallback"}
          </span>
        </div>
        <div className="flex items-center gap-2">
          <span className={classNames("font-mono text-[11px]", confidenceTone(candidate.confidence))}>
            {formatConfidence(candidate.confidence)}
          </span>
          <StatusBadge candidate={candidate} />
        </div>
      </div>

      <div className="mt-2.5 grid gap-2 sm:grid-cols-2">
        <label className="block">
          <span className="mb-1 block text-[10px] uppercase tracking-[0.08em] text-faint">Subject</span>
          <input
            value={candidate.subject}
            onChange={(event) => onEdit(candidate.candidate_id, { subject: event.target.value })}
            disabled={!editable}
            className={INPUT_CLASS}
            aria-label={`Subject for ${candidate.candidate_id}`}
          />
        </label>
        <label className="block">
          <span className="mb-1 block text-[10px] uppercase tracking-[0.08em] text-faint">Attribute</span>
          <input
            value={candidate.attribute}
            onChange={(event) => onEdit(candidate.candidate_id, { attribute: event.target.value })}
            disabled={!editable}
            className={INPUT_CLASS}
            aria-label={`Attribute for ${candidate.candidate_id}`}
          />
        </label>
      </div>

      <label className="mt-2 block">
        <span className="mb-1 block text-[10px] uppercase tracking-[0.08em] text-faint">Value</span>
        <input
          value={candidate.value}
          onChange={(event) => onEdit(candidate.candidate_id, { value: event.target.value })}
          disabled={!editable}
          className={INPUT_CLASS}
          aria-label={`Value for ${candidate.candidate_id}`}
        />
      </label>

      <div className="mt-2 grid gap-2 sm:grid-cols-2">
        <label className="block">
          <span className="mb-1 block text-[10px] uppercase tracking-[0.08em] text-faint">Category</span>
          <select
            value={candidate.category}
            onChange={(event) =>
              onEdit(candidate.candidate_id, {
                category: event.target.value as MemoryCategory,
              })
            }
            disabled={!editable}
            className={INPUT_CLASS}
            aria-label={`Category for ${candidate.candidate_id}`}
          >
            {MEMORY_CATEGORIES.map((category) => (
              <option key={category} value={category}>
                {category}
              </option>
            ))}
          </select>
        </label>
        <div>
          <div className="mb-1 flex items-center justify-between">
            <span className="text-[10px] uppercase tracking-[0.08em] text-faint">Confidence</span>
            <span className="font-mono text-[10px] text-muted">{candidate.confidence.toFixed(2)}</span>
          </div>
          <input
            type="range"
            min={0}
            max={1}
            step={0.01}
            value={candidate.confidence}
            onChange={(event) =>
              onEdit(candidate.candidate_id, { confidence: Number(event.target.value) })
            }
            disabled={!editable}
            className="h-8 w-full accent-[#8B9CFB]"
            aria-label={`Confidence for ${candidate.candidate_id}`}
          />
        </div>
      </div>

      <div className="mt-2 rounded border border-line bg-sidebar px-2.5 py-2">
        <p className="text-[10px] uppercase tracking-[0.08em] text-faint">Source text</p>
        <p className="mt-1 text-[11px] leading-5 text-muted">“{candidate.source_text}”</p>
        {candidate.temporal.temporal_expression && (
          <p className="mt-1 font-mono text-[10px] text-faint">
            temporal: {candidate.temporal.temporal_expression}
            {candidate.temporal.valid_from ? ` · from ${candidate.temporal.valid_from.slice(0, 10)}` : ""}
            {candidate.temporal.valid_to ? ` · to ${candidate.temporal.valid_to.slice(0, 10)}` : ""}
          </p>
        )}
      </div>

      {candidate.status === "approved" && (
        <p className="mt-2 flex items-center gap-1.5 text-[11px] text-success">
          <Check className="h-3.5 w-3.5" aria-hidden="true" />
          Saved as memory {candidate.memory_id} · appears in the Memory Explorer and dashboard.
        </p>
      )}

      {candidate.status === "rejected" && (
        <p className="mt-2 text-[11px] text-faint">
          Kept for audit, not saved as a memory
          {candidate.rejection_reason ? ` · ${candidate.rejection_reason}` : "."}
        </p>
      )}

      {candidate.status === "pending_review" && !candidate.decision_type && (
        <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
          <p className="flex items-center gap-1.5 text-[10px] text-faint">
            <ShieldCheck className="h-3 w-3" aria-hidden="true" />
            Check existing memories before it becomes a memory
          </p>

          {confirmingReject ? (
            <div className="flex items-center gap-1.5">
              <span className="text-[11px] text-muted">Reject this candidate?</span>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => setConfirmingReject(false)}
                disabled={busy}
              >
                Cancel
              </Button>
              <Button
                variant="primary"
                size="sm"
                onClick={() => {
                  setConfirmingReject(false);
                  onReject(candidate.candidate_id);
                }}
                disabled={busy}
              >
                Confirm reject
              </Button>
            </div>
          ) : (
            <div className="flex items-center gap-1.5">
              <Button
                variant="secondary"
                size="sm"
                icon={<X className="h-3.5 w-3.5" />}
                onClick={() => setConfirmingReject(true)}
                disabled={busy}
              >
                Reject
              </Button>
              <Button
                variant="primary"
                size="sm"
                icon={
                  busy ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <GitCompare className="h-3.5 w-3.5" />
                  )
                }
                onClick={() => onAnalyze(candidate.candidate_id)}
                disabled={busy}
              >
                {busy ? "Analysing…" : "Review conflicts"}
              </Button>
            </div>
          )}
        </div>
      )}

      {candidate.decision_type && (
        <ReasoningDecisionPanel
          candidate={candidate}
          busy={busy}
          onConfirm={() => onConfirm(candidate.candidate_id)}
          onResolve={(decision) => onResolve(candidate.candidate_id, decision)}
          onClarify={(text) => onClarify(candidate.candidate_id, text)}
        />
      )}
    </li>
  );
}
