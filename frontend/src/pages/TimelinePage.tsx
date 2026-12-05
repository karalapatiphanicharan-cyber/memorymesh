import { Clock3, ShieldCheck, Split } from "lucide-react";
import { LoadingState } from "../components/common/LoadingState";
import { PageHeader } from "../components/common/PageHeader";
import { PageContainer } from "../components/layout/PageContainer";
import { TimelineFilters } from "../components/timeline/TimelineFilters";
import { TimelineList } from "../components/timeline/TimelineList";
import { useTimeline } from "../hooks/useTimeline";

const LEGEND = [
  { label: "Created", description: "A new assertion entered the store.", color: "bg-success" },
  { label: "Updated", description: "An existing memory was amended in place.", color: "bg-info" },
  { label: "Replaced", description: "The previous value was closed and kept as history.", color: "bg-warning" },
  { label: "Conflict", description: "A contradiction was detected or resolved.", color: "bg-danger" },
  { label: "Archived", description: "Excluded from retrieval, retained for audit.", color: "bg-faint" },
];

export function TimelinePage() {
  const { entries, filter, setFilter, counts, isLoading } = useTimeline();

  return (
    <PageContainer>
      <PageHeader
        title="Memory Timeline"
        description="See how your information changes over time."
      />

      <div className="mt-4 grid gap-3 xl:grid-cols-[minmax(0,1fr)_320px]">
        <div className="space-y-3">
          <div className="surface p-3">
            <TimelineFilters filter={filter} counts={counts} onChange={setFilter} />
          </div>

          {isLoading ? (
            <LoadingState variant="rows" rows={6} />
          ) : (
            <TimelineList entries={entries} />
          )}
        </div>

        <aside className="space-y-3">
          <div className="surface p-4">
            <h2 className="flex items-center gap-2 text-[13px] font-medium text-ink">
              <Clock3 className="h-4 w-4 text-faint" aria-hidden="true" />
              Reading the timeline
            </h2>
            <p className="mt-1.5 text-[12px] leading-5 text-muted">
              Each entry is an append-only audit record. Historical values stay visible after they stop being current.
            </p>
            <ul className="mt-3 space-y-2">
              {LEGEND.map((item) => (
                <li key={item.label} className="flex gap-2.5">
                  <span className={`mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full ${item.color}`} aria-hidden="true" />
                  <div>
                    <p className="text-[12px] text-ink">{item.label}</p>
                    <p className="text-[11px] leading-4 text-faint">{item.description}</p>
                  </div>
                </li>
              ))}
            </ul>
          </div>

          <div className="surface p-4">
            <h2 className="flex items-center gap-2 text-[13px] font-medium text-ink">
              <Split className="h-4 w-4 text-faint" aria-hidden="true" />
              Two time axes
            </h2>
            <dl className="mt-2.5 space-y-2.5 text-[11px] leading-4">
              <div>
                <dt className="font-medium text-muted">Valid time</dt>
                <dd className="text-faint">When the fact was true in the world (valid_from → valid_to).</dd>
              </div>
              <div>
                <dt className="font-medium text-muted">Transaction time</dt>
                <dd className="text-faint">When MemoryMesh recorded and versioned it (created_at, updated_at).</dd>
              </div>
            </dl>
            <p className="mt-3 flex items-start gap-1.5 border-t border-line pt-3 text-[11px] leading-4 text-faint">
              <ShieldCheck className="mt-px h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              Past-tense statements never supersede a current fact — they create a closed interval.
            </p>
          </div>
        </aside>
      </div>
    </PageContainer>
  );
}
