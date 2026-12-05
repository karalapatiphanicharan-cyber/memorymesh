import {
  Archive,
  FilePlus2,
  GitCompare,
  PencilLine,
  ShieldCheck,
  Undo2,
} from "lucide-react";
import type { TimelineEntry } from "../../hooks/useTimeline";
import { EVENT_LABELS } from "../../types/event";
import { formatTime } from "../../utils/dateUtils";
import { classNames } from "../../utils/formatters";
import { MemoryStatusBadge } from "../memories/MemoryStatusBadge";

const ICONS = {
  CREATED: FilePlus2,
  UPDATED: PencilLine,
  REPLACED: Undo2,
  CONFLICT_DETECTED: GitCompare,
  CONFLICT_RESOLVED: ShieldCheck,
  ARCHIVED: Archive,
} as const;

const TONES: Record<string, string> = {
  CREATED: "border-success-soft bg-success-soft text-success",
  UPDATED: "border-info-soft bg-info-soft text-info",
  REPLACED: "border-warning-soft bg-warning-soft text-warning",
  CONFLICT_DETECTED: "border-danger-soft bg-danger-soft text-danger",
  CONFLICT_RESOLVED: "border-info-soft bg-info-soft text-info",
  ARCHIVED: "border-line bg-surface text-muted",
};

export function TimelineItem({ entry, isLast }: { entry: TimelineEntry; isLast: boolean }) {
  const { event, memory } = entry;
  const Icon = ICONS[event.event_type];
  const isHistorical = memory?.status === "historical" || memory?.status === "archived";

  return (
    <li className="relative pb-5 pl-10 last:pb-0">
      {!isLast && (
        <span className="absolute left-[15px] top-8 h-[calc(100%-2rem)] w-px bg-line" aria-hidden="true" />
      )}
      <span
        className={classNames(
          "absolute left-0 top-0 flex h-8 w-8 items-center justify-center rounded-full border",
          TONES[event.event_type],
        )}
      >
        <Icon className="h-3.5 w-3.5" aria-hidden="true" />
      </span>

      <div className="surface p-3.5">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-[12px] font-medium text-ink">{EVENT_LABELS[event.event_type]}</span>
          <span className="font-mono text-[10px] text-faint">{formatTime(event.timestamp)}</span>
          <span className="text-[11px] text-faint">·</span>
          <span className="font-mono text-[10px] text-faint">{event.memory_id}</span>
          {memory && (
            <>
              <span className="text-[11px] text-faint">·</span>
              <span className="text-[11px] text-muted">{memory.attribute}</span>
              <MemoryStatusBadge status={memory.status} />
            </>
          )}
        </div>

        {(event.previous_value || event.new_value) && (
          <p className="mt-2 flex flex-wrap items-center gap-1.5 font-mono text-[11px]">
            <span className={isHistorical ? "text-faint line-through" : "text-muted"}>
              {event.previous_value ?? "—"}
            </span>
            <span className="text-faint">→</span>
            <span className="text-ink">{event.new_value ?? "closed"}</span>
          </p>
        )}

        <p className="mt-2 text-[12px] leading-5 text-muted">{event.explanation}</p>

        <div className="mt-2 flex flex-wrap items-center gap-2">
          <span className="rounded border border-line bg-surface px-1.5 py-0.5 text-[10px] text-faint">
            Source: {event.source}
          </span>
          {isHistorical && (
            <span className="rounded border border-line px-1.5 py-0.5 text-[10px] text-faint">
              Historical record · not returned by default retrieval
            </span>
          )}
        </div>
      </div>
    </li>
  );
}
