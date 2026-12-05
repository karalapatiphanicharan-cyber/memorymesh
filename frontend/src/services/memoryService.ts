import { ApiRequestError, http } from "./api";
import { refreshWorkspace, type Page } from "./workspaceService";
import type { MemoryEvent } from "../types/event";
import type { EventType } from "../types/event";
import type { Memory, MemoryFilters, MemoryInput } from "../types/memory";
import type { MemorySortKey } from "../utils/searchUtils";

export interface MemoryQueryOptions {
  sortKey?: MemorySortKey;
  sortDirection?: "asc" | "desc";
  limit?: number;
}

function buildQuery(filters: MemoryFilters | undefined, options: MemoryQueryOptions): string {
  const params = new URLSearchParams();
  params.set("limit", String(options.limit ?? 100));
  params.set("sort_by", options.sortKey ?? "updated_at");
  params.set("sort_order", options.sortDirection ?? "desc");

  if (filters) {
    if (filters.query.trim()) params.set("search", filters.query.trim());
    if (filters.category !== "all") params.set("category", filters.category);
    if (filters.status !== "all") params.set("status", filters.status);
    if (filters.source !== "all") params.set("source", filters.source);
    if (filters.dateFrom) params.set("date_from", filters.dateFrom);
    if (filters.dateTo) params.set("date_to", filters.dateTo);
  }
  return params.toString();
}

export async function getMemories(
  filters?: MemoryFilters,
  options: MemoryQueryOptions = {},
): Promise<Memory[]> {
  const page = await http<Page<Memory>>(`/api/memories?${buildQuery(filters, options)}`);
  return page.items;
}

export async function getMemoryById(memoryId: string): Promise<Memory | null> {
  try {
    return await http<Memory>(`/api/memories/${encodeURIComponent(memoryId)}`);
  } catch (error) {
    if (error instanceof ApiRequestError && error.status === 404) return null;
    throw error;
  }
}

export async function createMemory(input: MemoryInput): Promise<Memory> {
  const created = await http<Memory>("/api/memories", {
    method: "POST",
    body: JSON.stringify({
      subject: input.subject.trim(),
      attribute: input.attribute.trim(),
      value: input.value.trim(),
      category: input.category,
      context: input.context.trim(),
      confidence: input.confidence,
      source: input.source,
      status: input.status,
    }),
  });
  await refreshWorkspace();
  return created;
}

export async function updateMemory(
  memoryId: string,
  input: MemoryInput,
): Promise<Memory> {
  const updated = await http<Memory>(`/api/memories/${encodeURIComponent(memoryId)}`, {
    method: "PUT",
    body: JSON.stringify({
      subject: input.subject.trim(),
      attribute: input.attribute.trim(),
      value: input.value.trim(),
      category: input.category,
      context: input.context.trim(),
      confidence: input.confidence,
      source: input.source,
      status: input.status,
    }),
  });
  await refreshWorkspace();
  return updated;
}

/** Soft delete: the backend archives the record and keeps its audit trail. */
export async function deleteMemory(memoryId: string): Promise<void> {
  await http(`/api/memories/${encodeURIComponent(memoryId)}`, { method: "DELETE" });
  await refreshWorkspace();
}

const HISTORY_EVENT_TYPES: Record<string, EventType> = {
  CREATED: "CREATED",
  UPDATED: "UPDATED",
  REPLACED: "REPLACED",
  ARCHIVED: "ARCHIVED",
  CONFLICT_RESOLUTION: "UPDATED",
};

interface HistoryEntry {
  history_id: string;
  change_type: string;
  reason: string | null;
  changed_at: string;
  previous_data: Record<string, unknown> | null;
  updated_data: Record<string, unknown> | null;
}

/**
 * Version snapshots rendered as timeline entries. The immutable history is the
 * source; values come from the stored before/after documents.
 */
export async function getMemoryHistory(memoryId: string): Promise<MemoryEvent[]> {
  const response = await http<{ history: HistoryEntry[] }>(
    `/api/memories/${encodeURIComponent(memoryId)}/history`,
  );

  return response.history.map((entry) => {
    const previous = entry.previous_data?.value;
    const next = entry.updated_data?.value;
    return {
      event_id: entry.history_id,
      memory_id: memoryId,
      event_type: HISTORY_EVENT_TYPES[entry.change_type] ?? "UPDATED",
      previous_value: typeof previous === "string" ? previous : null,
      new_value: typeof next === "string" ? next : null,
      timestamp: entry.changed_at,
      explanation: entry.reason ?? `Version recorded (${entry.change_type}).`,
      source: "Memory history",
    };
  });
}
