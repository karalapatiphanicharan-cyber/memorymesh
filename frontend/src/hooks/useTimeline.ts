import { useMemo, useState } from "react";
import type { EventType, MemoryEvent } from "../types/event";
import type { Memory } from "../types/memory";
import { useDatabase } from "./useDatabase";

export type TimelineFilter = "all" | "created" | "updated" | "replaced" | "conflicts" | "archived";

export interface TimelineEntry {
  event: MemoryEvent;
  memory: Memory | undefined;
}

const FILTER_TYPES: Record<TimelineFilter, EventType[] | null> = {
  all: null,
  created: ["CREATED"],
  updated: ["UPDATED"],
  replaced: ["REPLACED"],
  conflicts: ["CONFLICT_DETECTED", "CONFLICT_RESOLVED"],
  archived: ["ARCHIVED"],
};

export function useTimeline() {
  const { db, isLoading } = useDatabase();
  const [filter, setFilter] = useState<TimelineFilter>("all");

  const entries = useMemo<TimelineEntry[]>(() => {
    const memoryMap = new Map(db.memories.map((memory) => [memory.memory_id, memory]));
    const allowed = FILTER_TYPES[filter];

    return db.events
      .filter((event) => !allowed || allowed.includes(event.event_type))
      .map((event) => ({ event, memory: memoryMap.get(event.memory_id) }))
      .sort(
        (a, b) =>
          new Date(b.event.timestamp).getTime() - new Date(a.event.timestamp).getTime(),
      );
  }, [db.events, db.memories, filter]);

  const counts = useMemo(() => {
    const result: Record<string, number> = { all: db.events.length };
    (Object.keys(FILTER_TYPES) as TimelineFilter[]).forEach((key) => {
      const allowed = FILTER_TYPES[key];
      if (!allowed) return;
      result[key] = db.events.filter((event) => allowed.includes(event.event_type)).length;
    });
    return result;
  }, [db.events]);

  return { entries, filter, setFilter, counts, isLoading };
}
