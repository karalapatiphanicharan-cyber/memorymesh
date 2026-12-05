import { Pencil, Trash2, X } from "lucide-react";
import { useEffect } from "react";
import type { Memory } from "../../types/memory";
import { formatDate, formatDateTime } from "../../utils/dateUtils";
import { classNames, formatConfidence } from "../../utils/formatters";
import { confidenceTone } from "../../utils/memoryUtils";
import { IconButton } from "../common/IconButton";
import { MemoryHistory } from "./MemoryHistory";
import { MemoryStatusBadge } from "./MemoryStatusBadge";

interface MemoryDetailPanelProps {
  memory: Memory;
  related: Memory[];
  onClose: () => void;
  onEdit: (memory: Memory) => void;
  onDelete: (memory: Memory) => void;
  onSelectRelated: (memory: Memory) => void;
}

function DetailRow({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-4 border-b border-line py-2.5 last:border-b-0">
      <dt className="shrink-0 text-[11px] uppercase tracking-[0.06em] text-faint">{label}</dt>
      <dd className="min-w-0 text-right text-[12px] text-ink">{children}</dd>
    </div>
  );
}

export function MemoryDetailPanel({
  memory,
  related,
  onClose,
  onEdit,
  onDelete,
  onSelectRelated,
}: MemoryDetailPanelProps) {
  useEffect(() => {
    const handleKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    document.addEventListener("keydown", handleKey);
    return () => {
      document.body.style.overflow = previousOverflow;
      document.removeEventListener("keydown", handleKey);
    };
  }, [onClose]);

  return (
    <div className="fixed inset-0 z-40 flex justify-end">
      <div className="absolute inset-0 animate-fade-in bg-black/60" onClick={onClose} aria-hidden="true" />
      <aside
        role="dialog"
        aria-modal="true"
        aria-label={`Memory details: ${memory.attribute}`}
        className="relative flex h-full w-full max-w-[460px] animate-slide-in-right flex-col border-l border-line-strong bg-card"
      >
        <div className="flex items-start justify-between gap-3 border-b border-line px-5 py-4">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <MemoryStatusBadge status={memory.status} />
              <span className="font-mono text-[10px] uppercase tracking-[0.06em] text-faint">
                {memory.memory_id}
              </span>
            </div>
            <h2 className="mt-2 text-[17px] font-semibold leading-6 text-ink">{memory.attribute}</h2>
            <p className="mt-0.5 text-[13px] leading-5 text-muted">{memory.value}</p>
          </div>
          <IconButton label="Close details" size="sm" onClick={onClose} icon={<X className="h-4 w-4" />} />
        </div>

        <div className="flex-1 overflow-y-auto px-5 py-4">
          <div className="mb-4">
            <div className="mb-1.5 flex items-center justify-between">
              <span className="text-[10px] font-medium uppercase tracking-[0.1em] text-faint">Confidence</span>
              <span className={classNames("font-mono text-[11px]", confidenceTone(memory.confidence))}>
                {formatConfidence(memory.confidence)}
              </span>
            </div>
            <div className="h-1 w-full overflow-hidden rounded-full bg-surface">
              <div
                className="h-full rounded-full bg-accent"
                style={{ width: `${Math.round(memory.confidence * 100)}%` }}
              />
            </div>
          </div>

          <section aria-labelledby="fact-details">
            <h3 id="fact-details" className="mb-1 text-[10px] font-medium uppercase tracking-[0.1em] text-faint">
              Fact
            </h3>
            <dl>
              <DetailRow label="Subject">{memory.subject}</DetailRow>
              <DetailRow label="Attribute">{memory.attribute}</DetailRow>
              <DetailRow label="Value">{memory.value}</DetailRow>
              <DetailRow label="Category">{memory.category}</DetailRow>
              <DetailRow label="Status">{memory.status}</DetailRow>
              <DetailRow label="Source">{memory.source}</DetailRow>
            </dl>
          </section>

          <section aria-labelledby="temporal-details" className="mt-4">
            <h3 id="temporal-details" className="mb-1 text-[10px] font-medium uppercase tracking-[0.1em] text-faint">
              Timeline
            </h3>
            <dl>
              <DetailRow label="Created">
                <span className="font-mono text-[11px]">{formatDateTime(memory.created_at)}</span>
              </DetailRow>
              <DetailRow label="Updated">
                <span className="font-mono text-[11px]">{formatDateTime(memory.updated_at)}</span>
              </DetailRow>
              <DetailRow label="Valid from">
                <span className="font-mono text-[11px]">{formatDate(memory.valid_from)}</span>
              </DetailRow>
              <DetailRow label="Valid to">
                <span className="font-mono text-[11px]">{formatDate(memory.valid_to)}</span>
              </DetailRow>
            </dl>
          </section>

          <section aria-labelledby="context-details" className="mt-4">
            <h3 id="context-details" className="mb-1.5 text-[10px] font-medium uppercase tracking-[0.1em] text-faint">
              Context
            </h3>
            <p className="rounded-md border border-line bg-surface px-3 py-2.5 text-[12px] leading-5 text-muted">
              {memory.context || "No context was recorded for this memory."}
            </p>
          </section>

          <section aria-labelledby="related-details" className="mt-4">
            <h3 id="related-details" className="mb-2 text-[10px] font-medium uppercase tracking-[0.1em] text-faint">
              Related memories ({related.length})
            </h3>
            {related.length === 0 ? (
              <p className="text-[12px] text-faint">No relationships recorded yet.</p>
            ) : (
              <ul className="space-y-1.5">
                {related.map((item) => (
                  <li key={item.memory_id}>
                    <button
                      type="button"
                      onClick={() => onSelectRelated(item)}
                      className="flex w-full items-center justify-between gap-3 rounded-md border border-line bg-surface px-3 py-2 text-left transition-colors hover:border-line-strong"
                    >
                      <span className="min-w-0">
                        <span className="block truncate text-[12px] font-medium text-ink">{item.value}</span>
                        <span className="block truncate text-[11px] text-faint">{item.attribute}</span>
                      </span>
                      <MemoryStatusBadge status={item.status} withDot={false} />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section aria-labelledby="history-details" className="mt-5">
            <h3 id="history-details" className="mb-2 text-[10px] font-medium uppercase tracking-[0.1em] text-faint">
              History
            </h3>
            <MemoryHistory memoryId={memory.memory_id} />
          </section>
        </div>

        <div className="flex items-center gap-2 border-t border-line bg-sidebar px-5 py-3">
          <button
            type="button"
            onClick={() => onEdit(memory)}
            className="inline-flex h-9 flex-1 items-center justify-center gap-2 rounded-md border border-line bg-surface text-[13px] text-ink transition-colors hover:border-line-strong"
          >
            <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
            Edit memory
          </button>
          <button
            type="button"
            onClick={() => onDelete(memory)}
            className="inline-flex h-9 items-center justify-center gap-2 rounded-md border border-line px-3 text-[13px] text-danger transition-colors hover:border-danger-soft hover:bg-danger-soft"
          >
            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
            Archive
          </button>
        </div>
      </aside>
    </div>
  );
}
