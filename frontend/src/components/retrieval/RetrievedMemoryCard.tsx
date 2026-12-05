import { Database } from "lucide-react";
import type { RetrievalResult } from "../../types/retrieval";
import { Badge } from "../common/Badge";
import { RetrievalScoreIndicator } from "./RetrievalScoreIndicator";
import { SourceCitation } from "./SourceCitation";
import { TemporalStatusLabel } from "./TemporalStatusLabel";

interface RetrievedMemoryCardProps {
  result: RetrievalResult;
  compact?: boolean;
}

/** A retrieved memory with value, category, relevance, validity and provenance. */
export function RetrievedMemoryCard({ result, compact = false }: RetrievedMemoryCardProps) {
  return (
    <article className={compact ? "rounded-md border border-line bg-surface p-2.5" : "surface p-3"}>
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-1.5">
            <Badge tone="neutral">{result.category || "Other"}</Badge>
            <TemporalStatusLabel validity={result.validity} status={result.status} />
          </div>
          <p className="mt-1.5 text-[12px] font-medium leading-5 text-ink">{result.value}</p>
          {!compact && result.attribute && (
            <p className="mt-0.5 text-[11px] text-faint">
              {result.subject ? `${result.subject} · ` : ""}
              {result.attribute}
            </p>
          )}
        </div>
        <RetrievalScoreIndicator
          similarity={result.similarity_score}
          ranking={result.ranking_score}
          compact={compact}
        />
      </div>

      {!compact && result.context && (
        <p className="mt-2 line-clamp-2 text-[11px] leading-5 text-muted">{result.context}</p>
      )}

      <div className="mt-2 flex items-center justify-between gap-2 border-t border-line pt-2">
        <SourceCitation memoryId={result.memory_id} value={result.value} source={result.source} />
        {!compact && (
          <span className="inline-flex shrink-0 items-center gap-1 font-mono text-[10px] text-faint">
            <Database className="h-3 w-3" aria-hidden="true" />
            {result.memory_id}
          </span>
        )}
      </div>
    </article>
  );
}
