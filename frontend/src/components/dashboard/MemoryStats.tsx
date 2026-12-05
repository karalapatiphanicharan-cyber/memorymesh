import { Archive, GitCompare, Layers, Timer } from "lucide-react";
import type { DashboardStats } from "../../types/analytics";
import { StatCard } from "../common/StatCard";

export function MemoryStats({ stats }: { stats: DashboardStats }) {
  return (
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      <StatCard
        label="Total memories"
        value={stats.totalMemories}
        description="Every stored assertion, current and historical."
        icon={Layers}
        trend={stats.trends.total}
        accent="accent"
      />
      <StatCard
        label="Current memories"
        value={stats.currentMemories}
        description="Valid now and returned by default retrieval."
        icon={Timer}
        trend={stats.trends.current}
        accent="success"
      />
      <StatCard
        label="Historical memories"
        value={stats.historicalMemories}
        description="Closed intervals, preserved for traceability."
        icon={Archive}
        trend={stats.trends.historical}
        accent="info"
      />
      <StatCard
        label="Conflicts detected"
        value={stats.conflictsDetected}
        description="Contradictions recorded by the resolution engine."
        icon={GitCompare}
        trend={stats.trends.conflicts}
        accent="warning"
      />
    </div>
  );
}
