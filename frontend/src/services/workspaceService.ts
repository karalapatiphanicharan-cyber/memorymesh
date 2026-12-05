import type {
  ActivityPoint,
  AnalyticsOverview,
  CategorySlice,
  DashboardStats,
  StatusSlice,
} from "../types/analytics";
import type { MemoryConflict } from "../types/conflict";
import type { MemoryEvent } from "../types/event";
import type { Memory, MemoryCategory, MemoryStatus } from "../types/memory";
import type { MemoryRelation } from "../types/relation";
import { http, toErrorMessage } from "./api";
import { getDatabase, patchDatabase } from "./store";

interface Page<T> {
  items: T[];
  total: number;
  page: number;
  limit: number;
  pages: number;
}

interface ApiDashboard {
  total_memories: number;
  current_memories: number;
  historical_memories: number;
  disputed_memories: number;
  archived_memories: number;
  total_conflicts: number;
  pending_conflicts: number;
  resolved_conflicts: number;
  category_distribution: Array<{ category: MemoryCategory; count: number }>;
  status_distribution: Array<{ status: MemoryStatus; count: number }>;
  seven_day_activity: ActivityPoint[];
  recent_activity: Array<{
    event_id: string;
    memory_id: string;
    event_type: string;
    summary: string;
    timestamp: string;
  }>;
  recent_memories: Memory[];
  trends: { total: number; current: number; historical: number; conflicts: number };
}

/** Map the backend's snake_case analytics payload onto the UI model. */
export function mapAnalytics(raw: ApiDashboard): AnalyticsOverview {
  const stats: DashboardStats = {
    totalMemories: raw.total_memories,
    currentMemories: raw.current_memories,
    historicalMemories: raw.historical_memories,
    conflictsDetected: raw.total_conflicts,
    trends: raw.trends,
  };
  const activity: ActivityPoint[] = raw.seven_day_activity;
  const categories: CategorySlice[] = raw.category_distribution;
  const statuses: StatusSlice[] = raw.status_distribution;
  return { stats, activity, categories, statuses };
}

let loadPromise: Promise<void> | null = null;

/**
 * Fetch every collection the UI needs in one parallel pass.
 *
 * The dataset is small (a demo workspace), so one snapshot keeps the explorer,
 * graph, timeline, conflicts and dashboard consistent after each mutation.
 */
export function loadWorkspace(): Promise<void> {
  if (loadPromise) return loadPromise;

  patchDatabase({ isLoading: true, error: null });

  loadPromise = (async () => {
    try {
      const [memories, relations, conflicts, events, analytics] = await Promise.all([
        http<Page<Memory>>("/api/memories?limit=100&sort_by=updated_at&sort_order=desc"),
        http<Page<MemoryRelation>>("/api/relations?limit=100"),
        http<Page<MemoryConflict>>("/api/conflicts?limit=100"),
        http<Page<MemoryEvent>>("/api/events?limit=200"),
        http<ApiDashboard>("/api/analytics/dashboard"),
      ]);

      patchDatabase({
        memories: memories.items,
        relations: relations.items,
        conflicts: conflicts.items,
        events: events.items,
        analytics: mapAnalytics(analytics),
        isLoading: false,
        isLoaded: true,
        error: null,
      });
    } catch (error) {
      patchDatabase({ isLoading: false, error: toErrorMessage(error) });
    } finally {
      loadPromise = null;
    }
  })();

  return loadPromise;
}

/** Load once when the app boots; pages can also call `loadWorkspace` to retry. */
export function ensureWorkspace(): void {
  const current = getDatabase();
  if (current.isLoaded || current.isLoading) return;
  void loadWorkspace();
}

export async function refreshWorkspace(): Promise<void> {
  await loadWorkspace();
}

export type { Page };
