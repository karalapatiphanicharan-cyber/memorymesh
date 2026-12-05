import { AlertTriangle, GitCompare } from "lucide-react";
import type { MemoryProposal } from "../../types/chat";

const DECISION_COPY: Record<string, string> = {
  REPLACE: "The existing memory would become historical and a new current memory is created.",
  MODIFY: "The existing memory would be amended in place, keeping its previous snapshot.",
  COEXIST: "Both facts would be kept as independently valid memories.",
  REJECT: "The new statement would not be stored.",
};

interface ConflictWarningProps {
  proposal: MemoryProposal;
}

/** Shows the Phase 5 finding without any similarity/score debugging noise. */
export function ConflictWarning({ proposal }: ConflictWarningProps) {
  if (proposal.kind === "delete") return null;
  const decision = proposal.decision;
  const hasConflict =
    proposal.requires_review ||
    proposal.existing.length > 0 ||
    proposal.conflict_type === "contradiction" ||
    decision === "REPLACE" ||
    decision === "MODIFY";

  if (!hasConflict) return null;

  const tone = proposal.requires_review
    ? "border-warning-soft bg-warning-soft text-warning"
    : "border-info-soft bg-info-soft text-info";

  return (
    <div className={`rounded-md border px-2.5 py-2 ${tone}`}>
      <p className="flex items-center gap-1.5 text-[11px] font-medium">
        <GitCompare className="h-3.5 w-3.5" aria-hidden="true" />
        {proposal.requires_review
          ? "Conflicts with a stored memory — review required"
          : "Related to a stored memory"}
      </p>
      {proposal.explanation && (
        <p className="mt-1 text-[11px] leading-5 text-muted">{proposal.explanation}</p>
      )}
      {decision && (
        <p className="mt-1 text-[11px] leading-5 text-muted">
          {DECISION_COPY[decision] ?? `Proposed decision: ${decision}.`}
        </p>
      )}
      {proposal.analysis.review_questions && proposal.analysis.review_questions.length > 0 && (
        <ul className="mt-1 space-y-0.5">
          {proposal.analysis.review_questions.map((question) => (
            <li key={question} className="flex gap-1.5 text-[11px] leading-4">
              <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0" aria-hidden="true" />
              {question}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
