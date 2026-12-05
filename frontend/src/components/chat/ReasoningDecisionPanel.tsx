import {
  AlertTriangle,
  ArrowRight,
  Check,
  GitCompare,
  HelpCircle,
  Loader2,
  ShieldQuestion,
  Sparkles,
  XCircle,
} from "lucide-react";
import { useState } from "react";
import type { MemoryCandidate } from "../../types/candidate";
import {
  DECISION_LABELS,
  type DecisionType,
} from "../../types/reasoning";
import { classNames, formatConfidence } from "../../utils/formatters";
import { Button } from "../common/Button";

interface ReasoningDecisionPanelProps {
  candidate: MemoryCandidate;
  busy: boolean;
  onConfirm: () => void;
  onResolve: (decision: DecisionType) => void;
  onClarify: (clarification: string) => void;
}

const DECISIONS: DecisionType[] = ["REPLACE", "MODIFY", "COEXIST", "REJECT"];

const DECISION_TONE: Record<DecisionType, string> = {
  REPLACE: "border-warning-soft bg-warning-soft text-warning",
  MODIFY: "border-info-soft bg-info-soft text-info",
  COEXIST: "border-success-soft bg-success-soft text-success",
  REJECT: "border-line bg-surface text-muted",
};

function dateLabel(value: string | null): string {
  return value ? value.slice(0, 10) : "unknown";
}

export function ReasoningDecisionPanel({
  candidate,
  busy,
  onConfirm,
  onResolve,
  onClarify,
}: ReasoningDecisionPanelProps) {
  const [selected, setSelected] = useState<DecisionType>(
    candidate.decision_type ?? "COEXIST",
  );
  const [clarification, setClarification] = useState("");
  const decision = candidate.decision_type;
  if (!decision) return null;

  const finished =
    candidate.resolution_status === "resolved" ||
    candidate.resolution_status === "rejected";
  const questions = candidate.review_questions ?? [];
  const matches = candidate.matched_memories ?? [];
  const temporal = candidate.temporal_analysis;

  return (
    <div className="mt-2 rounded-md border border-line bg-surface p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5">
          <GitCompare className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
          <span className="text-[10px] font-medium uppercase tracking-[0.1em] text-faint">
            Conflict reasoning
          </span>
        </div>
        <div className="flex items-center gap-1.5">
          <span
            className={classNames(
              "rounded-full border px-2 py-0.5 text-[10px] font-medium",
              DECISION_TONE[decision],
            )}
          >
            {decision}
          </span>
          <span className="font-mono text-[10px] text-faint">
            {formatConfidence(candidate.decision_confidence ?? 0)}
          </span>
        </div>
      </div>

      <p className="mt-2 text-[12px] leading-5 text-muted">
        {candidate.decision_explanation}
      </p>

      {candidate.requires_review && !finished && (
        <div className="mt-2 rounded border border-warning-soft bg-warning-soft px-2.5 py-2">
          <p className="flex items-center gap-1.5 text-[11px] font-medium text-warning">
            <ShieldQuestion className="h-3.5 w-3.5" aria-hidden="true" />
            Manual review required
          </p>
          <ul className="mt-1 space-y-1">
            {questions.map((question) => (
              <li key={question} className="flex gap-1.5 text-[11px] leading-4 text-warning">
                <HelpCircle className="mt-0.5 h-3 w-3 shrink-0" aria-hidden="true" />
                {question}
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="mt-2.5 grid gap-2 sm:grid-cols-2">
        <div className="rounded border border-line bg-card px-2.5 py-2">
          <p className="text-[10px] uppercase tracking-[0.08em] text-faint">
            Incoming candidate
          </p>
          <p className="mt-1 text-[12px] font-medium text-ink">{candidate.value}</p>
          <p className="mt-0.5 text-[10px] text-muted">
            {candidate.subject} · {candidate.attribute}
          </p>
        </div>
        <div className="rounded border border-line bg-card px-2.5 py-2">
          <p className="flex items-center gap-1 text-[10px] uppercase tracking-[0.08em] text-faint">
            <Sparkles className="h-3 w-3" aria-hidden="true" />
            Temporal evidence
          </p>
          <p className="mt-1 font-mono text-[10px] leading-4 text-muted">
            {temporal?.relation ?? "unknown"} ·{" "}
            {temporal?.expression ?? "no expression"}
          </p>
          {temporal && (
            <p className="mt-0.5 font-mono text-[10px] text-faint">
              new {dateLabel(temporal.new_valid_from)} · old closes{" "}
              {dateLabel(temporal.old_valid_to)}
            </p>
          )}
        </div>
      </div>

      <div className="mt-2">
        <p className="text-[10px] uppercase tracking-[0.08em] text-faint">
          Matched existing memories
        </p>
        {matches.length === 0 ? (
          <p className="mt-1 text-[11px] text-muted">
            No related memory. This fact is stored independently.
          </p>
        ) : (
          <ul className="mt-1 space-y-1">
            {matches.map((memory) => (
              <li
                key={memory.memory_id}
                className="rounded border border-line bg-card px-2.5 py-1.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-1.5">
                  <span className="flex min-w-0 items-center gap-1.5 text-[11px]">
                    <span className="truncate font-medium text-ink">
                      {memory.value}
                    </span>
                    <ArrowRight className="h-3 w-3 shrink-0 text-faint" aria-hidden="true" />
                    <span className="truncate text-muted">{memory.attribute}</span>
                  </span>
                  <span className="font-mono text-[10px] text-faint">
                    {memory.status} · {formatConfidence(memory.score)}
                  </span>
                </div>
                <p className="mt-0.5 truncate text-[10px] text-faint">
                  {memory.reasons.join(" · ")}
                </p>
              </li>
            ))}
          </ul>
        )}
      </div>

      {candidate.affected_memory_ids.length > 0 && (
        <p className="mt-2 truncate font-mono text-[10px] text-faint">
          affected: {candidate.affected_memory_ids.join(", ")}
        </p>
      )}

      {finished ? (
        <p
          className={classNames(
            "mt-2 flex items-center gap-1.5 text-[11px]",
            candidate.resolution_status === "rejected" ? "text-faint" : "text-success",
          )}
        >
          <Check className="h-3.5 w-3.5" aria-hidden="true" />
          {candidate.resolution_status === "rejected"
            ? "Candidate rejected. No memory was created."
            : `Decision applied${candidate.memory_id ? ` · memory ${candidate.memory_id}` : ""}.`}
        </p>
      ) : (
        <>
          <div className="mt-2.5 flex flex-wrap items-center gap-1.5 border-t border-line pt-2.5">
            <Button
              variant="primary"
              size="sm"
              disabled={busy}
              icon={
                busy ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Check className="h-3.5 w-3.5" />
                )
              }
              onClick={onConfirm}
            >
              {busy ? "Applying…" : `Confirm ${decision}`}
            </Button>

            <select
              value={selected}
              onChange={(event) => setSelected(event.target.value as DecisionType)}
              disabled={busy}
              aria-label="Change proposed decision"
              className="h-8 rounded border border-line bg-card px-2 text-[11px] text-ink"
            >
              {DECISIONS.map((item) => (
                <option key={item} value={item}>
                  {DECISION_LABELS[item]}
                </option>
              ))}
            </select>
            <Button
              variant="secondary"
              size="sm"
              disabled={busy || selected === decision}
              onClick={() => onResolve(selected)}
            >
              Apply selected
            </Button>
          </div>

          <div className="mt-2 flex flex-wrap items-end gap-1.5">
            <label className="min-w-[180px] flex-1">
              <span className="mb-1 block text-[10px] uppercase tracking-[0.08em] text-faint">
                Need to clarify?
              </span>
              <input
                value={clarification}
                onChange={(event) => setClarification(event.target.value)}
                placeholder="For example: this changed in May"
                className="h-8 w-full rounded border border-line bg-card px-2 text-[11px] text-ink placeholder:text-faint focus:outline-none"
                disabled={busy}
                aria-label="Clarification"
              />
            </label>
            <Button
              variant="secondary"
              size="sm"
              disabled={busy || !clarification.trim()}
              onClick={() => onClarify(clarification.trim())}
            >
              Clarify & re-analyse
            </Button>
            <Button
              variant="ghost"
              size="sm"
              className="text-danger"
              disabled={busy}
              icon={<XCircle className="h-3.5 w-3.5" />}
              onClick={() => onResolve("REJECT")}
            >
              Reject candidate
            </Button>
          </div>
        </>
      )}

      {candidate.confidence < 0.65 && (
        <p className="mt-2 flex items-start gap-1.5 text-[10px] leading-4 text-faint">
          <AlertTriangle className="mt-px h-3 w-3 shrink-0" aria-hidden="true" />
          Low-evidence assertion. Review the source text before applying any decision.
        </p>
      )}
    </div>
  );
}
