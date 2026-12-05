import { useCallback, useMemo, useState } from "react";
import { toErrorMessage } from "../services/api";
import * as conflictService from "../services/conflictService";
import type { ConflictDecision, MemoryConflict } from "../types/conflict";
import { useDatabase } from "./useDatabase";

export type ConflictFilter = "all" | "pending" | "resolved" | "disputed" | "rejected";

export function useConflicts() {
  const { db, isLoading } = useDatabase();
  const [filter, setFilter] = useState<ConflictFilter>("all");
  const [pendingId, setPendingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const conflicts = useMemo(
    () =>
      db.conflicts
        .filter((conflict) => filter === "all" || conflict.status === filter)
        .sort(
          (a, b) =>
            new Date(b.detected_at).getTime() - new Date(a.detected_at).getTime(),
        ),
    [db.conflicts, filter],
  );

  const stats = useMemo(() => conflictService.getConflictStats(db.conflicts), [db.conflicts]);

  const memoryMap = useMemo(
    () => new Map(db.memories.map((memory) => [memory.memory_id, memory])),
    [db.memories],
  );

  const resolve = useCallback(
    async (conflictId: string, decision: ConflictDecision) => {
      setPendingId(conflictId);
      setError(null);
      try {
        return await conflictService.resolveConflict(conflictId, decision);
      } catch (cause) {
        setError(toErrorMessage(cause));
        throw cause;
      } finally {
        setPendingId(null);
      }
    },
    [],
  );

  const getMemory = (memoryId: string) => memoryMap.get(memoryId);

  return {
    conflicts,
    allConflicts: db.conflicts as MemoryConflict[],
    stats,
    filter,
    setFilter,
    resolve,
    pendingId,
    error,
    isLoading,
    getMemory,
  };
}
