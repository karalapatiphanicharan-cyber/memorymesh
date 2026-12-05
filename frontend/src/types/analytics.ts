import type { MemoryCategory, MemoryStatus } from "./memory";

export interface ActivityPoint {
  /** ISO date (yyyy-MM-dd) */
  date: string;
  created: number;
  updated: number;
}

export interface CategorySlice {
  category: MemoryCategory;
  count: number;
}

export interface StatusSlice {
  status: MemoryStatus;
  count: number;
}

export interface DashboardStats {
  totalMemories: number;
  currentMemories: number;
  historicalMemories: number;
  conflictsDetected: number;
  /** Percentage change vs. the previous seven days, computed by the API. */
  trends: {
    total: number;
    current: number;
    historical: number;
    conflicts: number;
  };
}

export interface AnalyticsOverview {
  stats: DashboardStats;
  activity: ActivityPoint[];
  categories: CategorySlice[];
  statuses: StatusSlice[];
}
