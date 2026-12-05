import { ArrowUpRight, X } from "lucide-react";
import { useNavigate } from "react-router-dom";
import type { GraphNodeData } from "../../types/api";
import type { Memory } from "../../types/memory";
import { formatDate, formatDateTime } from "../../utils/dateUtils";
import { classNames, formatConfidence } from "../../utils/formatters";
import { confidenceTone } from "../../utils/memoryUtils";
import { Badge } from "../common/Badge";
import { IconButton } from "../common/IconButton";
import { MemoryStatusBadge } from "../memories/MemoryStatusBadge";

interface RelatedNode {
  id: string;
  label: string;
  relation: string;
  suggested?: boolean;
  similarity?: number | null;
}

interface GraphDetailsPanelProps {
  data: GraphNodeData;
  memory?: Memory;
  related: RelatedNode[];
  onSelectNode: (nodeId: string) => void;
  onClose: () => void;
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-3 border-b border-line py-2 last:border-b-0">
      <dt className="text-[10px] uppercase tracking-[0.06em] text-faint">{label}</dt>
      <dd className="min-w-0 text-right text-[12px] text-ink">{value}</dd>
    </div>
  );
}

export function GraphDetailsPanel({ data, memory, related, onSelectNode, onClose }: GraphDetailsPanelProps) {
  const navigate = useNavigate();

  return (
    <div className="surface flex h-full flex-col">
      <div className="flex items-start justify-between gap-3 border-b border-line px-4 py-3">
        <div className="min-w-0">
          <Badge tone={data.kind === "conflict" ? "warning" : data.kind === "entity" ? "accent" : "neutral"} dot>
            {data.kind === "entity" ? "Entity node" : data.kind === "conflict" ? "Conflict node" : "Memory node"}
          </Badge>
          <h2 className="mt-2 truncate text-[14px] font-semibold text-ink">{data.label}</h2>
          <p className="truncate text-[11px] text-faint">
            {data.kind === "conflict" ? data.attribute : `ID ${memory?.memory_id ?? "—"}`}
          </p>
        </div>
        <IconButton label="Close details" size="sm" onClick={onClose} icon={<X className="h-4 w-4" />} />
      </div>

      <div className="flex-1 overflow-y-auto px-4 py-3">
        {memory ? (
          <>
            <p className="text-[13px] leading-5 text-ink">{memory.value}</p>

            <div className="mt-3 flex items-center gap-2">
              <MemoryStatusBadge status={memory.status} />
              <span className={classNames("font-mono text-[11px]", confidenceTone(memory.confidence))}>
                {formatConfidence(memory.confidence)}
              </span>
            </div>

            <dl className="mt-3">
              <Row label="Category" value={memory.category} />
              <Row label="Subject" value={memory.subject} />
              <Row label="Attribute" value={memory.attribute} />
              <Row label="Source" value={memory.source} />
              <Row label="Created" value={<span className="font-mono text-[11px]">{formatDateTime(memory.created_at)}</span>} />
              <Row label="Valid from" value={<span className="font-mono text-[11px]">{formatDate(memory.valid_from)}</span>} />
              <Row label="Valid to" value={<span className="font-mono text-[11px]">{formatDate(memory.valid_to)}</span>} />
            </dl>

            <button
              type="button"
              onClick={() => navigate(`/memories?q=${encodeURIComponent(memory.value)}`)}
              className="mt-3 inline-flex items-center gap-1.5 text-[12px] text-accent transition-colors hover:text-accent-hover"
            >
              Open in Memory Explorer
              <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </>
        ) : (
          <dl>
            <Row label="Type" value={data.kind} />
            <Row label="Value" value={data.value} />
            <Row label="Category" value={data.category} />
            <Row label="Status" value={data.status} />
            {data.kind === "conflict" && (
              <Row label="Confidence" value={<span className="font-mono text-[11px]">{formatConfidence(data.confidence)}</span>} />
            )}
          </dl>
        )}

        {data.kind === "conflict" && (
          <button
            type="button"
            onClick={() => navigate("/conflicts")}
            className="mt-3 inline-flex items-center gap-1.5 text-[12px] text-accent transition-colors hover:text-accent-hover"
          >
            Review this conflict
            <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        )}

        <section className="mt-5">
          <h3 className="text-[10px] font-medium uppercase tracking-[0.1em] text-faint">
            Related nodes ({related.length})
          </h3>
          {related.length === 0 ? (
            <p className="mt-2 text-[11px] text-faint">No edges are attached to this node.</p>
          ) : (
            <ul className="mt-2 space-y-1.5">
              {related.map((item) => (
                <li key={`${item.id}-${item.relation}`}>
                  <button
                    type="button"
                    onClick={() => onSelectNode(item.id)}
                    className="w-full rounded border border-line bg-surface px-2.5 py-2 text-left transition-colors hover:border-line-strong"
                  >
                    <span className="block truncate text-[11px] text-ink">{item.label}</span>
                    <span
                      className={`block text-[10px] uppercase tracking-[0.06em] ${
                        item.suggested ? "text-violet" : "text-faint"
                      }`}
                    >
                      {item.relation}
                      {item.suggested && item.similarity != null
                        ? ` · ${item.similarity.toFixed(2)}`
                        : ""}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
