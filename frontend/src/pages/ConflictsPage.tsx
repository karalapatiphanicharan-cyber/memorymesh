import { CheckCircle2, Clock3, GitCompare, ShieldQuestion } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { EmptyState } from "../components/common/EmptyState";
import { LoadingState } from "../components/common/LoadingState";
import { PageHeader } from "../components/common/PageHeader";
import { StatCard } from "../components/common/StatCard";
import { Tabs } from "../components/common/Tabs";
import { useToast } from "../components/common/Toast";
import { ConflictCard } from "../components/conflicts/ConflictCard";
import { ConflictComparison } from "../components/conflicts/ConflictComparison";
import { ConflictResolutionPanel } from "../components/conflicts/ConflictResolutionPanel";
import { PageContainer } from "../components/layout/PageContainer";
import { useConflicts, type ConflictFilter } from "../hooks/useConflicts";
import type { ConflictDecision } from "../types/conflict";

export function ConflictsPage() {
  const {
    conflicts,
    allConflicts,
    stats,
    filter,
    setFilter,
    resolve,
    pendingId,
    isLoading,
    getMemory,
  } = useConflicts();
  const { notify } = useToast();
  const [selectedId, setSelectedId] = useState<string | null>(null);

  useEffect(() => {
    if (!selectedId && conflicts.length > 0) {
      setSelectedId(conflicts[0].conflict_id);
    }
  }, [conflicts, selectedId]);

  const selected = useMemo(
    () => conflicts.find((conflict) => conflict.conflict_id === selectedId) ?? conflicts[0] ?? null,
    [conflicts, selectedId],
  );

  const handleResolve = async (decision: ConflictDecision) => {
    if (!selected) return;
    try {
      const result = await resolve(selected.conflict_id, decision);
      notify({
        tone: decision === "REJECT" || decision === "DISPUTE" ? "info" : "success",
        title: decision === "DISPUTE" ? "Marked as disputed" : "Conflict updated",
        description: result.message,
      });
    } catch {
      notify({
        tone: "error",
        title: "Could not update the conflict",
        description: "Please try again.",
      });
    }
  };

  const tabs = [
    { id: "all", label: "All", count: stats.total },
    { id: "pending", label: "Pending", count: stats.pending },
    { id: "resolved", label: "Resolved", count: stats.resolved },
    { id: "disputed", label: "Disputed", count: stats.disputed },
    { id: "rejected", label: "Rejected", count: stats.rejected },
  ];

  return (
    <PageContainer width="wide">
      <PageHeader
        title="Memory Conflicts"
        description="Review inconsistencies and manage changing information."
      />

      <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Total conflicts"
          value={stats.total}
          description="Every contradiction recorded in the store."
          icon={GitCompare}
          accent="accent"
        />
        <StatCard
          label="Pending review"
          value={stats.pending}
          description="Waiting for a human decision."
          icon={Clock3}
          accent="warning"
        />
        <StatCard
          label="Resolved"
          value={stats.resolved}
          description="Decided automatically or by a reviewer."
          icon={CheckCircle2}
          accent="success"
        />
        <StatCard
          label="Disputed"
          value={stats.disputed}
          description="Both values remain open for context."
          icon={ShieldQuestion}
          accent="info"
        />
      </div>

      <div className="mt-4 surface p-3">
        <Tabs
          ariaLabel="Filter conflicts"
          variant="pill"
          value={filter}
          onChange={(value) => setFilter(value as ConflictFilter)}
          items={tabs}
        />
      </div>

      <div className="mt-3 grid gap-3 lg:grid-cols-[340px_minmax(0,1fr)]">
        <div className="space-y-2">
          {isLoading ? (
            <LoadingState variant="rows" rows={4} />
          ) : conflicts.length === 0 ? (
            <EmptyState
              icon={GitCompare}
              title="Nothing in this queue"
              description="No conflicts match the selected status. Switch back to All to see the full history."
              compact
            />
          ) : (
            conflicts.map((conflict) => (
              <ConflictCard
                key={conflict.conflict_id}
                conflict={conflict}
                oldMemory={getMemory(conflict.old_memory_id)}
                newMemory={getMemory(conflict.new_memory_id)}
                active={selected?.conflict_id === conflict.conflict_id}
                onSelect={() => setSelectedId(conflict.conflict_id)}
              />
            ))
          )}
        </div>

        <div className="space-y-3">
          {selected ? (
            <>
              <ConflictComparison
                conflict={selected}
                oldMemory={getMemory(selected.old_memory_id)}
                newMemory={getMemory(selected.new_memory_id)}
              />
              <ConflictResolutionPanel
                conflict={selected}
                isBusy={pendingId === selected.conflict_id}
                onResolve={handleResolve}
              />
            </>
          ) : (
            !isLoading && (
              <EmptyState
                icon={GitCompare}
                title="Select a conflict"
                description={`${allConflicts.length} conflicts are recorded. Choose one from the queue to compare the two memories.`}
              />
            )
          )}
        </div>
      </div>
    </PageContainer>
  );
}
