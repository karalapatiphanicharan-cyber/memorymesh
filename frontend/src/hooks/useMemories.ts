import { useCallback, useEffect, useMemo, useState } from "react";
import { toErrorMessage } from "../services/api";
import * as memoryService from "../services/memoryService";
import type { Memory, MemoryFilters, MemoryInput, MemoryStatus } from "../types/memory";
import { EMPTY_FILTERS } from "../types/memory";
import type { MemorySortKey } from "../utils/searchUtils";
import { useDatabase } from "./useDatabase";

/**
 * Search, filters and sorting are executed by the backend; the shared cache
 * keeps the full workspace for lookups (detail drawer, related memories).
 */
export function useMemories(initialFilters: Partial<MemoryFilters> = {}) {
  const { db, isLoading: isWorkspaceLoading } = useDatabase();
  const [filters, setFilters] = useState<MemoryFilters>({ ...EMPTY_FILTERS, ...initialFilters });
  const [sortKey, setSortKey] = useState<MemorySortKey>("updated_at");
  const [sortDirection, setSortDirection] = useState<"asc" | "desc">("desc");
  const [memories, setMemories] = useState<Memory[]>([]);
  const [isMutating, setIsMutating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const allMemories = db.memories;

  useEffect(() => {
    let cancelled = false;
    const debounce = filters.query.trim() ? 250 : 0;

    const timer = setTimeout(() => {
      memoryService
        .getMemories(filters, { sortKey, sortDirection })
        .then((items) => {
          if (!cancelled) {
            setMemories(items);
            setError(null);
          }
        })
        .catch((cause) => {
          if (!cancelled) setError(toErrorMessage(cause));
        });
    }, debounce);

    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [filters, sortKey, sortDirection, db.memories]);

  const statusCounts = useMemo(() => {
    const counts: Record<MemoryStatus, number> = {
      current: 0,
      historical: 0,
      disputed: 0,
      archived: 0,
    };
    for (const memory of allMemories) counts[memory.status] += 1;
    return counts;
  }, [allMemories]);

  const updateFilter = useCallback(
    <K extends keyof MemoryFilters>(key: K, value: MemoryFilters[K]) => {
      setFilters((current) => ({ ...current, [key]: value }));
    },
    [],
  );

  const resetFilters = useCallback(() => setFilters({ ...EMPTY_FILTERS }), []);

  const toggleSort = useCallback((key: MemorySortKey) => {
    setSortKey((currentKey) => {
      if (currentKey === key) {
        setSortDirection((direction) => (direction === "asc" ? "desc" : "asc"));
        return currentKey;
      }
      setSortDirection(key === "attribute" ? "asc" : "desc");
      return key;
    });
  }, []);

  const runMutation = useCallback(async <T,>(operation: () => Promise<T>): Promise<T> => {
    setIsMutating(true);
    setError(null);
    try {
      return await operation();
    } catch (cause) {
      setError(toErrorMessage(cause));
      throw cause;
    } finally {
      setIsMutating(false);
    }
  }, []);

  const createMemory = useCallback(
    (input: MemoryInput) => runMutation(() => memoryService.createMemory(input)),
    [runMutation],
  );

  const updateMemory = useCallback(
    (memoryId: string, input: MemoryInput) =>
      runMutation(() => memoryService.updateMemory(memoryId, input)),
    [runMutation],
  );

  const deleteMemory = useCallback(
    (memoryId: string) => runMutation(() => memoryService.deleteMemory(memoryId)),
    [runMutation],
  );

  return {
    memories,
    allMemories,
    filters,
    updateFilter,
    resetFilters,
    statusCounts,
    sortKey,
    sortDirection,
    toggleSort,
    isLoading: isWorkspaceLoading,
    isMutating,
    error,
    createMemory,
    updateMemory,
    deleteMemory,
    getMemoryById: (id: string): Memory | undefined =>
      allMemories.find((memory) => memory.memory_id === id),
  };
}
