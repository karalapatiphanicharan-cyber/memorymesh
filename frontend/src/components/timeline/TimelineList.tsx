import { CalendarClock } from "lucide-react";
import { Fragment } from "react";
import type { TimelineEntry } from "../../hooks/useTimeline";
import { formatDate, formatDayKey } from "../../utils/dateUtils";
import { EmptyState } from "../common/EmptyState";
import { TimelineItem } from "./TimelineItem";

export function TimelineList({ entries }: { entries: TimelineEntry[] }) {
  if (entries.length === 0) {
    return (
      <EmptyState
        icon={CalendarClock}
        title="No events in this view"
        description="No memory changes match the selected filter. Choose another event type to see the audit trail."
      />
    );
  }

  let lastDay = "";

  return (
    <ol className="relative">
      {entries.map((entry, index) => {
        const day = formatDayKey(entry.event.timestamp);
        const showDay = day !== lastDay;
        lastDay = day;

        return (
          <Fragment key={entry.event.event_id}>
            {showDay && (
              <li className="mb-3 flex items-center gap-2 pl-10 first:mt-0">
                <span className="text-[11px] font-medium uppercase tracking-[0.08em] text-faint">
                  {formatDate(entry.event.timestamp)}
                </span>
                <span className="h-px flex-1 bg-line" aria-hidden="true" />
              </li>
            )}
            <TimelineItem entry={entry} isLast={index === entries.length - 1} />
          </Fragment>
        );
      })}
    </ol>
  );
}
