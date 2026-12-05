import { useEffect, useState } from "react";
import { getMemoryHistory } from "../../services/memoryService";
import type { MemoryEvent } from "../../types/event";
import { formatDateTime } from "../../utils/dateUtils";
import { EVENT_LABELS } from "../../types/event";
import { Badge } from "../common/Badge";
import { LoadingState } from "../common/LoadingState";

const TONE: Record<string, "success" | "warning" | "info" | "neutral" | "danger"> = {
  CREATED: "success",
  UPDATED: "info",
  REPLACED: "warning",
  CONFLICT_DETECTED: "danger",
  CONFLICT_RESOLVED: "info",
  ARCHIVED: "neutral",
};

export function MemoryHistory({ memoryId }: { memoryId: string }) {
  const [events, setEvents] = useState<MemoryEvent[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setIsLoading(true);
    getMemoryHistory(memoryId)
      .then((result) => {
        if (!cancelled) setEvents(result);
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [memoryId]);

  if (isLoading) return <LoadingState label="Loading history…" className="py-6" />;

  if (events.length === 0) {
    return <p className="py-3 text-[12px] text-faint">No recorded events for this memory.</p>;
  }

  return (
    <ol className="relative space-y-3 border-l border-line pl-4">
      {events.map((event) => (
        <li key={event.event_id} className="relative">
          <span
            className="absolute -left-[21px] top-1.5 h-2 w-2 rounded-full border border-canvas bg-line-strong"
            aria-hidden="true"
          />
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={TONE[event.event_type] ?? "neutral"} dot>
              {EVENT_LABELS[event.event_type]}
            </Badge>
            <time className="font-mono text-[11px] text-faint" dateTime={event.timestamp}>
              {formatDateTime(event.timestamp)}
            </time>
          </div>
          <p className="mt-1 text-[12px] leading-5 text-muted">{event.explanation}</p>
          {(event.previous_value || event.new_value) && (
            <p className="mt-1 font-mono text-[11px] text-faint">
              {event.previous_value ?? "—"} <span className="text-faint">→</span>{" "}
              {event.new_value ?? "closed"}
            </p>
          )}
        </li>
      ))}
    </ol>
  );
}
