import { ArrowRight, FilePlus2, GitCompare, History, PencilLine, Undo2 } from "lucide-react";
import { Link } from "react-router-dom";
import type { MemoryEvent } from "../../types/event";
import { EVENT_LABELS } from "../../types/event";
import { formatRelative } from "../../utils/dateUtils";
import { classNames } from "../../utils/formatters";

const ICONS = {
  CREATED: FilePlus2,
  UPDATED: PencilLine,
  REPLACED: Undo2,
  CONFLICT_DETECTED: GitCompare,
  CONFLICT_RESOLVED: GitCompare,
  ARCHIVED: History,
} as const;

const TONES: Record<string, string> = {
  CREATED: "bg-success-soft text-success",
  UPDATED: "bg-info-soft text-info",
  REPLACED: "bg-warning-soft text-warning",
  CONFLICT_DETECTED: "bg-danger-soft text-danger",
  CONFLICT_RESOLVED: "bg-info-soft text-info",
  ARCHIVED: "bg-surface text-muted",
};

export function RecentActivity({ events }: { events: MemoryEvent[] }) {
  return (
    <div className="surface flex h-full flex-col">
      <div className="flex items-center justify-between border-b border-line px-4 py-3.5">
        <div>
          <h2 className="text-[14px] font-semibold text-ink">Recent activity</h2>
          <p className="mt-0.5 text-[12px] text-muted">Latest changes in the memory store.</p>
        </div>
        <Link
          to="/timeline"
          className="inline-flex items-center gap-1 text-[12px] text-muted transition-colors hover:text-ink"
        >
          Timeline
          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
        </Link>
      </div>

      <ul className="flex-1 divide-y divide-line">
        {events.map((event) => {
          const Icon = ICONS[event.event_type];
          return (
            <li key={event.event_id} className="flex items-start gap-3 px-4 py-3">
              <span
                className={classNames(
                  "mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full",
                  TONES[event.event_type],
                )}
              >
                <Icon className="h-3.5 w-3.5" aria-hidden="true" />
              </span>
              <div className="min-w-0 flex-1">
                <p className="truncate text-[12px] font-medium text-ink">
                  {EVENT_LABELS[event.event_type]} · {event.new_value ?? event.previous_value ?? "memory"}
                </p>
                <p className="mt-0.5 line-clamp-2 text-[11px] leading-4 text-muted">{event.explanation}</p>
              </div>
              <time className="whitespace-nowrap text-[10px] text-faint" dateTime={event.timestamp}>
                {formatRelative(event.timestamp)}
              </time>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
