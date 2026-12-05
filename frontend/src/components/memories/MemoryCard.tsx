import { ChevronRight } from "lucide-react";
import type { Memory } from "../../types/memory";
import { formatDate } from "../../utils/dateUtils";
import { classNames, formatConfidence } from "../../utils/formatters";
import { confidenceTone } from "../../utils/memoryUtils";
import { MemoryStatusBadge } from "./MemoryStatusBadge";

interface MemoryCardProps {
  memory: Memory;
  onSelect: (memory: Memory) => void;
}

export function MemoryCard({ memory, onSelect }: MemoryCardProps) {
  return (
    <button
      type="button"
      onClick={() => onSelect(memory)}
      className="flex w-full items-start gap-3 rounded-card border border-line bg-card p-3.5 text-left transition-colors hover:border-line-strong"
    >
      <div className="min-w-0 flex-1">
        <div className="flex items-start justify-between gap-2">
          <p className="truncate text-[13px] font-medium text-ink">{memory.value}</p>
          <MemoryStatusBadge status={memory.status} />
        </div>
        <p className="mt-0.5 truncate text-[11px] text-faint">
          {memory.subject} · {memory.attribute} · {memory.category}
        </p>
        <div className="mt-2 flex items-center gap-3 text-[11px] text-muted">
          <span className="font-mono">{memory.memory_id}</span>
          <span className={classNames("font-mono", confidenceTone(memory.confidence))}>
            {formatConfidence(memory.confidence)}
          </span>
          <span>{formatDate(memory.updated_at)}</span>
        </div>
      </div>
      <ChevronRight className="mt-0.5 h-4 w-4 shrink-0 text-faint" aria-hidden="true" />
    </button>
  );
}
