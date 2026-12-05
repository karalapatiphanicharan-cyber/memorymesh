import { ArrowRightLeft, Sparkles } from "lucide-react";
import type { MemoryConflict } from "../../types/conflict";
import type { Memory } from "../../types/memory";
import { formatDateTime } from "../../utils/dateUtils";
import { classNames, formatConfidence } from "../../utils/formatters";
import { confidenceTone } from "../../utils/memoryUtils";
import { Badge } from "../common/Badge";
import { MemoryStatusBadge } from "../memories/MemoryStatusBadge";

interface ConflictComparisonProps {
  conflict: MemoryConflict;
  oldMemory?: Memory;
  newMemory?: Memory;
}

function MemorySide({
  title,
  memory,
  accent,
}: {
  title: string;
  memory?: Memory;
  accent: "neutral" | "warning";
}) {
  return (
    <div
      className={classNames(
        "rounded-md border p-3",
        accent === "warning" ? "border-warning-soft bg-warning-soft" : "border-line bg-surface",
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <p className="text-[10px] font-medium uppercase tracking-[0.1em] text-faint">{title}</p>
        {memory && <MemoryStatusBadge status={memory.status} />}
      </div>

      {memory ? (
        <>
          <p className="mt-2 text-[14px] font-medium leading-5 text-ink">{memory.value}</p>
          <p className="mt-0.5 text-[11px] text-muted">
            {memory.subject} · {memory.attribute}
          </p>
          <dl className="mt-2.5 space-y-1 border-t border-line pt-2 text-[11px]">
            <div className="flex justify-between gap-2">
              <dt className="text-faint">Source</dt>
              <dd className="truncate text-muted">{memory.source}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-faint">Recorded</dt>
              <dd className="font-mono text-muted">{formatDateTime(memory.created_at)}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-faint">Confidence</dt>
              <dd className={classNames("font-mono", confidenceTone(memory.confidence))}>
                {formatConfidence(memory.confidence)}
              </dd>
            </div>
          </dl>
          <p className="mt-2 line-clamp-3 border-t border-line pt-2 text-[11px] leading-4 text-faint">
            {memory.context}
          </p>
        </>
      ) : (
        <p className="mt-2 text-[12px] text-faint">This memory is no longer in the store.</p>
      )}
    </div>
  );
}

export function ConflictComparison({ conflict, oldMemory, newMemory }: ConflictComparisonProps) {
  return (
    <div className="surface overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-3">
        <div>
          <h2 className="text-[14px] font-semibold capitalize text-ink">
            {conflict.conflict_type} conflict
          </h2>
          <p className="mt-0.5 font-mono text-[10px] text-faint">{conflict.conflict_id}</p>
        </div>
        <div className="flex items-center gap-2">
          <Badge tone="neutral" mono>
            {conflict.status}
          </Badge>
          <Badge tone="accent" mono>
            {conflict.suggested_action}
          </Badge>
        </div>
      </div>

      <div className="grid gap-3 p-4 md:grid-cols-2">
        <MemorySide title="Existing memory" memory={oldMemory} accent="neutral" />
        <MemorySide title="Incoming memory" memory={newMemory} accent="warning" />
      </div>

      <div className="border-t border-line bg-sidebar px-4 py-3">
        <div className="flex items-center gap-2">
          <ArrowRightLeft className="h-3.5 w-3.5 text-faint" aria-hidden="true" />
          <h3 className="text-[11px] font-medium uppercase tracking-[0.08em] text-faint">
            Why this was flagged
          </h3>
        </div>
        <p className="mt-1.5 text-[12px] leading-5 text-muted">{conflict.explanation}</p>

        <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2">
          <span className="inline-flex items-center gap-1.5 text-[11px] text-muted">
            <Sparkles className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
            Detector confidence
            <span className={classNames("font-mono", confidenceTone(conflict.confidence))}>
              {formatConfidence(conflict.confidence)}
            </span>
          </span>
          <span className="text-[11px] text-muted">
            Suggested action <span className="font-mono text-ink">{conflict.suggested_action}</span>
          </span>
          {conflict.resolution && (
            <span className="text-[11px] text-muted">
              Applied <span className="font-mono text-ink">{conflict.resolution}</span>
            </span>
          )}
          <span className="text-[11px] text-faint">
            Detected {formatDateTime(conflict.detected_at)}
          </span>
        </div>
      </div>
    </div>
  );
}
