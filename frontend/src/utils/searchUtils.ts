import type { Memory, MemoryFilters } from "../types/memory";
import { formatDayKey } from "./dateUtils";

/** Case-insensitive match across subject, attribute, value, context and id. */
export function matchesQuery(memory: Memory, query: string): boolean {
  const needle = query.trim().toLowerCase();
  if (!needle) return true;
  return [
    memory.subject,
    memory.attribute,
    memory.value,
    memory.context,
    memory.category,
    memory.memory_id,
  ].some((field) => field.toLowerCase().includes(needle));
}

export function filterMemories(memories: Memory[], filters: MemoryFilters): Memory[] {
  return memories.filter((memory) => {
    if (!matchesQuery(memory, filters.query)) return false;
    if (filters.category !== "all" && memory.category !== filters.category) return false;
    if (filters.status !== "all" && memory.status !== filters.status) return false;
    if (filters.source !== "all" && memory.source !== filters.source) return false;

    const updated = formatDayKey(memory.updated_at);
    if (filters.dateFrom && updated < filters.dateFrom) return false;
    if (filters.dateTo && updated > filters.dateTo) return false;
    return true;
  });
}

export type MemorySortKey = "updated_at" | "created_at" | "confidence" | "attribute";

export function sortMemories(
  memories: Memory[],
  key: MemorySortKey,
  direction: "asc" | "desc",
): Memory[] {
  const sorted = [...memories].sort((a, b) => {
    if (key === "confidence") return a.confidence - b.confidence;
    if (key === "attribute") return a.attribute.localeCompare(b.attribute);
    return new Date(a[key]).getTime() - new Date(b[key]).getTime();
  });
  return direction === "asc" ? sorted : sorted.reverse();
}

export function countActiveFilters(filters: MemoryFilters): number {
  return [
    filters.query.trim() !== "",
    filters.category !== "all",
    filters.status !== "all",
    filters.source !== "all",
    filters.dateFrom !== "",
    filters.dateTo !== "",
  ].filter(Boolean).length;
}
