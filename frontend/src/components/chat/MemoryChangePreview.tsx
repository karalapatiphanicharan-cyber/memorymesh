import { ArrowRight, Clock, Trash2 } from "lucide-react";
import type { ExistingMemorySummary, MemoryProposal } from "../../types/chat";
import { formatConfidence } from "../../utils/formatters";

function MemoryLine({ memory }: { memory: ExistingMemorySummary }) {
  return (
    <span className="min-w-0">
      <span className="block truncate text-[12px] font-medium text-ink">
        {memory.value}
      </span>
      <span className="block truncate text-[10px] text-faint">
        {memory.subject ? `${memory.subject} · ` : ""}
        {memory.attribute}
        {memory.status ? ` · ${memory.status}` : ""}
      </span>
    </span>
  );
}

interface MemoryChangePreviewProps {
  proposal: MemoryProposal;
}

/** Proposed fields and, for a change, the existing memory beside them. */
export function MemoryChangePreview({ proposal }: MemoryChangePreviewProps) {
  if (proposal.kind === "delete") {
    const target = proposal.target_memory;
    return (
      <div className="rounded-md border border-danger-soft bg-danger-soft px-2.5 py-2">
        <p className="flex items-center gap-1.5 text-[11px] font-medium text-danger">
          <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
          Memory to archive
        </p>
        {target && (
          <div className="mt-1.5 rounded border border-line bg-card px-2.5 py-1.5">
            <MemoryLine memory={target} />
            <p className="mt-0.5 font-mono text-[10px] text-faint">{target.memory_id}</p>
          </div>
        )}
      </div>
    );
  }

  const proposed = proposal.proposed;
  if (!proposed) return null;

  return (
    <div className="space-y-2">
      {proposal.kind === "update" && proposal.existing.length > 0 && (
        <div className="rounded-md border border-line bg-sidebar p-2.5">
          <p className="text-[10px] uppercase tracking-[0.08em] text-faint">
            Stored memory
          </p>
          <div className="mt-1.5 space-y-1">
            {proposal.existing.slice(0, 3).map((memory) => (
              <div key={memory.memory_id} className="rounded border border-line bg-card px-2.5 py-1.5">
                <MemoryLine memory={memory} />
              </div>
            ))}
          </div>
          <div className="my-2 flex items-center gap-1.5 text-[10px] text-faint">
            <ArrowRight className="h-3 w-3" aria-hidden="true" />
            proposed change
          </div>
          <div className="rounded border border-accent/25 bg-accent-soft px-2.5 py-1.5">
            <span className="block text-[12px] font-medium text-ink">{proposed.value}</span>
            <span className="block text-[10px] text-muted">
              {proposed.subject} · {proposed.attribute} · {proposed.category}
            </span>
          </div>
        </div>
      )}

      {proposal.kind === "add" && (
        <dl className="grid gap-x-3 gap-y-1.5 rounded-md border border-line bg-sidebar p-2.5 sm:grid-cols-2">
          <div>
            <dt className="text-[10px] uppercase tracking-[0.08em] text-faint">Subject</dt>
            <dd className="mt-0.5 text-[12px] text-ink">{proposed.subject}</dd>
          </div>
          <div>
            <dt className="text-[10px] uppercase tracking-[0.08em] text-faint">Category</dt>
            <dd className="mt-0.5 text-[12px] text-ink">{proposed.category}</dd>
          </div>
          <div>
            <dt className="text-[10px] uppercase tracking-[0.08em] text-faint">Attribute</dt>
            <dd className="mt-0.5 text-[12px] text-ink">{proposed.attribute}</dd>
          </div>
          <div>
            <dt className="text-[10px] uppercase tracking-[0.08em] text-faint">Value</dt>
            <dd className="mt-0.5 text-[12px] font-medium text-ink">{proposed.value}</dd>
          </div>
          <div className="sm:col-span-2">
            <dt className="text-[10px] uppercase tracking-[0.08em] text-faint">Context</dt>
            <dd className="mt-0.5 text-[11px] leading-5 text-muted">
              {proposed.context || "—"}
            </dd>
          </div>
          <div className="sm:col-span-2 flex flex-wrap items-center gap-3">
            <span className="text-[10px] text-faint">
              Confidence <span className="font-mono text-muted">{formatConfidence(proposed.confidence)}</span>
            </span>
            {proposed.temporal?.temporal_expression && (
              <span className="inline-flex items-center gap-1 text-[10px] text-faint">
                <Clock className="h-3 w-3" aria-hidden="true" />
                {proposed.temporal.temporal_expression}
              </span>
            )}
          </div>
        </dl>
      )}
    </div>
  );
}
