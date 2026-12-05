import { ArrowRight } from "lucide-react";
import type { ConflictStatus, MemoryConflict } from "../../types/conflict";
import type { Memory } from "../../types/memory";
import { formatRelative } from "../../utils/dateUtils";
import { classNames, formatConfidence } from "../../utils/formatters";
import { Badge } from "../common/Badge";

const STATUS_TONE: Record<ConflictStatus, "warning" | "success" | "danger" | "neutral"> = {
  pending: "warning",
  resolved: "success",
  disputed: "danger",
  rejected: "neutral",
};

interface ConflictCardProps {
  conflict: MemoryConflict;
  oldMemory?: Memory;
  newMemory?: Memory;
  active: boolean;
  onSelect: () => void;
}

export function ConflictCard({ conflict, oldMemory, newMemory, active, onSelect }: ConflictCardProps) {
  return (
    <button
      type="button"
      onClick={onSelect}
      aria-pressed={active}
      className={classNames(
        "w-full rounded-card border p-3 text-left transition-colors",
        active ? "border-accent bg-raised" : "border-line bg-card hover:border-line-strong",
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <Badge tone={STATUS_TONE[conflict.status]} dot>
          {conflict.status}
        </Badge>
        <span className="font-mono text-[10px] text-faint">
          {formatRelative(conflict.detected_at)}
        </span>
      </div>

      <div className="mt-2 flex items-center gap-1.5 text-[12px]">
        <span className="truncate text-muted line-through decoration-faint">
          {oldMemory?.value ?? "unknown"}
        </span>
        <ArrowRight className="h-3 w-3 shrink-0 text-faint" aria-hidden="true" />
        <span className="truncate font-medium text-ink">{newMemory?.value ?? "unknown"}</span>
      </div>

      <p className="mt-1 truncate text-[11px] text-faint">
        {conflict.conflict_type} · suggested {conflict.suggested_action} ·{" "}
        <span className="font-mono">{formatConfidence(conflict.confidence)}</span>
      </p>
    </button>
  );
}
