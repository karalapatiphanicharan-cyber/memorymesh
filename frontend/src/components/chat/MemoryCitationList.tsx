import { ArrowUpRight, BookOpen } from "lucide-react";
import { Link } from "react-router-dom";
import type { Citation } from "../../types/chat";
import { Badge } from "../common/Badge";

function validityLabel(citation: Citation): string {
  const validity = citation.validity ?? {};
  if (!validity.known) return "validity unknown";
  if (validity.valid_to) {
    return `${(validity.valid_from ?? "").slice(0, 10) || "?"} → ${validity.valid_to.slice(0, 10)}`;
  }
  return validity.valid_from ? `since ${validity.valid_from.slice(0, 10)}` : "current";
}

interface MemoryCitationListProps {
  citations: Citation[];
}

/** Real stored-memory references attached to an evidence-based answer. */
export function MemoryCitationList({ citations }: MemoryCitationListProps) {
  if (citations.length === 0) return null;

  return (
    <div className="w-full">
      <div className="flex items-center gap-1.5 text-[10px] font-medium uppercase tracking-[0.1em] text-faint">
        <BookOpen className="h-3 w-3" aria-hidden="true" />
        Sources
      </div>
      <ul className="mt-1.5 space-y-1.5">
        {citations.map((citation) => (
          <li key={citation.memory_id}>
            <Link
              to={`/memories?memory=${encodeURIComponent(citation.memory_id)}`}
              className="group flex items-start justify-between gap-3 rounded-md border border-line bg-surface px-2.5 py-2 transition-colors hover:border-line-strong"
            >
              <span className="min-w-0">
                <span className="flex flex-wrap items-center gap-1.5">
                  <Badge tone="neutral">{citation.category || "Other"}</Badge>
                  <span className="text-[11px] text-faint">
                    {citation.status === "historical" ? "historical" : citation.status || "current"} ·{" "}
                    {validityLabel(citation)}
                  </span>
                </span>
                <span className="mt-1 block truncate text-[12px] font-medium text-ink">
                  {citation.value || citation.snippet}
                </span>
                <span className="mt-0.5 block truncate text-[10px] text-faint">
                  {citation.attribute ? `${citation.attribute} · ` : ""}
                  {citation.memory_id}
                </span>
              </span>
              <ArrowUpRight
                className="mt-0.5 h-3.5 w-3.5 shrink-0 text-faint transition-colors group-hover:text-accent"
                aria-hidden="true"
              />
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
