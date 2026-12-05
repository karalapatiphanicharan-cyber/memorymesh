import { useMemo } from "react";
import { ActivityChart } from "../components/dashboard/ActivityChart";
import { CategoryChart } from "../components/dashboard/CategoryChart";
import { MemoryStats } from "../components/dashboard/MemoryStats";
import { QuickActions } from "../components/dashboard/QuickActions";
import { RecentActivity } from "../components/dashboard/RecentActivity";
import { RecentMemories } from "../components/dashboard/RecentMemories";
import { StatusChart } from "../components/dashboard/StatusChart";
import { PageContainer } from "../components/layout/PageContainer";
import { PageHeader } from "../components/common/PageHeader";
import { LoadingState } from "../components/common/LoadingState";
import { useDatabase } from "../hooks/useDatabase";
import { useSystemStatus } from "../hooks/useSystemStatus";

export function DashboardPage() {
  const { db, isLoading, error } = useDatabase();
  const { status } = useSystemStatus();
  const analytics = db.analytics;
  const mode = error || !status ? "checking" : status.mode;

  const recentEvents = useMemo(
    () =>
      [...db.events]
        .sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime())
        .slice(0, 5),
    [db.events],
  );

  const recentMemories = useMemo(
    () =>
      [...db.memories]
        .sort((a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime())
        .slice(0, 5),
    [db.memories],
  );

  return (
    <PageContainer>
      <PageHeader
        title="Memory Overview"
        description="Your knowledge, organized and evolving over time."
        eyebrow={
          <span className="inline-flex items-center gap-1.5 rounded-full border border-line bg-card px-2.5 py-1 text-[11px] text-muted">
            <span
              className={
                mode === "full"
                  ? "h-1.5 w-1.5 rounded-full bg-success"
                  : mode === "degraded"
                    ? "h-1.5 w-1.5 rounded-full bg-warning"
                    : mode === "offline"
                      ? "h-1.5 w-1.5 rounded-full bg-danger"
                      : "h-1.5 w-1.5 rounded-full bg-faint"
              }
              aria-hidden="true"
            />
            {mode === "full"
              ? "Full AI mode · FastAPI + MongoDB"
              : mode === "degraded"
                ? "Degraded mode · core memory available"
                : mode === "offline"
                  ? "Offline · backend unavailable"
                  : "Checking system status"}
          </span>
        }
      />

      {isLoading || !analytics ? (
        <LoadingState variant="rows" rows={6} className="mt-5" />
      ) : (
        <div className="mt-5 space-y-3">
          <MemoryStats stats={analytics.stats} />

          <div className="grid gap-3 lg:grid-cols-3">
            <div className="lg:col-span-2">
              <ActivityChart data={analytics.activity} />
            </div>
            <StatusChart data={analytics.statuses} />
          </div>

          <div className="grid gap-3 lg:grid-cols-3">
            <RecentActivity events={recentEvents} />
            <div className="lg:col-span-2">
              <RecentMemories memories={recentMemories} />
            </div>
          </div>

          <QuickActions />

          <CategoryChart data={analytics.categories} />
        </div>
      )}
    </PageContainer>
  );
}
