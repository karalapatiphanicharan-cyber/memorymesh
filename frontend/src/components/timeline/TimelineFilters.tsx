import type { TimelineFilter } from "../../hooks/useTimeline";
import { Tabs } from "../common/Tabs";

const FILTERS: Array<{ id: TimelineFilter; label: string }> = [
  { id: "all", label: "All events" },
  { id: "created", label: "Created" },
  { id: "updated", label: "Updated" },
  { id: "replaced", label: "Replaced" },
  { id: "conflicts", label: "Conflicts" },
  { id: "archived", label: "Archived" },
];

interface TimelineFiltersProps {
  filter: TimelineFilter;
  counts: Record<string, number>;
  onChange: (filter: TimelineFilter) => void;
}

export function TimelineFilters({ filter, counts, onChange }: TimelineFiltersProps) {
  return (
    <Tabs
      ariaLabel="Filter timeline events"
      variant="pill"
      value={filter}
      onChange={(value) => onChange(value as TimelineFilter)}
      items={FILTERS.map((item) => ({ ...item, count: counts[item.id] ?? 0 }))}
    />
  );
}
