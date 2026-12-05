import { Sparkles, X } from "lucide-react";
import type { GraphResponse } from "../../types/api";
import { Badge } from "../common/Badge";
import { IconButton } from "../common/IconButton";

type GraphEdge = GraphResponse["edges"][number];

interface GraphEdgeDetailsProps {
  edge: GraphEdge;
  graph: GraphResponse;
  onSelectNode: (nodeId: string) => void;
  onClose: () => void;
}

function nodeLabel(graph: GraphResponse, id: string): string {
  return graph.nodes.find((node) => node.id === id)?.data.label ?? id;
}

/** Relationship details for a selected edge, including semantic suggestions. */
export function GraphEdgeDetails({ edge, graph, onSelectNode, onClose }: GraphEdgeDetailsProps) {
  return (
    <div className="surface flex h-full flex-col">
      <div className="flex items-start justify-between gap-3 border-b border-line px-4 py-3">
        <div>
          <Badge tone={edge.suggested ? "violet" : "neutral"} dot>
            {edge.suggested ? "Suggested relationship" : "Stored relationship"}
          </Badge>
          <h2 className="mt-2 text-[14px] font-semibold text-ink">
            {edge.label || edge.relation_type || edge.type}
          </h2>
          <p className="font-mono text-[10px] text-faint">{edge.id}</p>
        </div>
        <IconButton label="Close details" size="sm" onClick={onClose} icon={<X className="h-4 w-4" />} />
      </div>

      <div className="flex-1 overflow-y-auto px-4 py-3 text-[12px]">
        {edge.suggested && (
          <div className="rounded-md border border-[#A78BFA]/30 bg-violet-soft p-2.5 text-[11px] leading-5 text-violet">
            <p className="flex items-center gap-1.5 font-medium">
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              Similarity suggestion
            </p>
            <p className="mt-1 text-muted">
              This link comes from embedding similarity only. It is not a stored fact,
              contradiction or supersession, and it is never applied automatically.
            </p>
          </div>
        )}

        <dl className="mt-3">
          <div className="flex justify-between gap-3 border-b border-line py-2">
            <dt className="text-[10px] uppercase tracking-[0.06em] text-faint">From</dt>
            <dd className="text-right">
              <button
                type="button"
                onClick={() => onSelectNode(edge.source)}
                className="text-[12px] text-accent hover:text-accent-hover"
              >
                {nodeLabel(graph, edge.source)}
              </button>
            </dd>
          </div>
          <div className="flex justify-between gap-3 border-b border-line py-2">
            <dt className="text-[10px] uppercase tracking-[0.06em] text-faint">To</dt>
            <dd className="text-right">
              <button
                type="button"
                onClick={() => onSelectNode(edge.target)}
                className="text-[12px] text-accent hover:text-accent-hover"
              >
                {nodeLabel(graph, edge.target)}
              </button>
            </dd>
          </div>
          <div className="flex justify-between gap-3 border-b border-line py-2">
            <dt className="text-[10px] uppercase tracking-[0.06em] text-faint">Type</dt>
            <dd className="font-mono text-[11px] text-ink">{edge.relation_type ?? edge.type}</dd>
          </div>
          {edge.similarity_score !== undefined && edge.similarity_score !== null && (
            <div className="flex justify-between gap-3 py-2">
              <dt className="text-[10px] uppercase tracking-[0.06em] text-faint">Similarity</dt>
              <dd className="font-mono text-[11px] text-ink">{edge.similarity_score.toFixed(3)}</dd>
            </div>
          )}
        </dl>
      </div>
    </div>
  );
}
