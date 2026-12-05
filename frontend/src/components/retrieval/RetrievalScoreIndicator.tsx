import { clamp, formatPercent } from "../../utils/formatters";

interface RetrievalScoreIndicatorProps {
  similarity: number;
  ranking?: number;
  compact?: boolean;
}

/**
 * Similarity is a relevance signal, not a probability or a confidence that a
 * fact is true. The tooltip states this explicitly.
 */
export function RetrievalScoreIndicator({
  similarity,
  ranking,
  compact = false,
}: RetrievalScoreIndicatorProps) {
  const value = clamp(similarity);
  return (
    <span
      className="inline-flex items-center gap-2"
      title="Semantic relevance, not a calibrated probability. It never proves a contradiction."
    >
      <span className="h-1 w-12 overflow-hidden rounded-full bg-surface" aria-hidden="true">
        <span
          className="block h-full rounded-full bg-accent"
          style={{ width: `${Math.round(value * 100)}%` }}
        />
      </span>
      <span className="font-mono text-[10px] text-muted">{formatPercent(value)}</span>
      {!compact && ranking !== undefined && ranking !== similarity && (
        <span className="font-mono text-[10px] text-faint">rank {ranking.toFixed(2)}</span>
      )}
    </span>
  );
}
