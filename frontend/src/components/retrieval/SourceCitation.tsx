import { ArrowUpRight } from "lucide-react";
import { Link } from "react-router-dom";
import type { RetrievalSource } from "../../types/retrieval";
import { truncate } from "../../utils/formatters";

interface SourceCitationProps {
  memoryId: string;
  value?: string | null;
  source?: RetrievalSource | null;
}

/** Traceable provenance: original source label, captured text and memory link. */
export function SourceCitation({ memoryId, value, source }: SourceCitationProps) {
  const label = source?.source || source?.source_type || "Stored memory";
  return (
    <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-[10px] text-faint">
      <span className="uppercase tracking-[0.06em]">Source</span>
      <span className="text-muted">{label}</span>
      {source?.source_text && (
        <span className="min-w-0 max-w-full truncate text-muted" title={source.source_text}>
          “{truncate(source.source_text, 90)}”
        </span>
      )}
      <Link
        to={`/memories?memory=${encodeURIComponent(memoryId)}${
          value ? `&q=${encodeURIComponent(value)}` : ""
        }`}
        className="inline-flex items-center gap-1 text-accent transition-colors hover:text-accent-hover"
      >
        Open memory
        <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
      </Link>
    </div>
  );
}
