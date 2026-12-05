import { GitCompare, Network, Sparkles } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Button } from "../components/common/Button";
import { LoadingState } from "../components/common/LoadingState";
import { PageHeader } from "../components/common/PageHeader";
import { Select } from "../components/common/Select";
import { PageContainer } from "../components/layout/PageContainer";
import { GraphDetailsPanel } from "../components/graph/GraphDetailsPanel";
import { GraphEdgeDetails } from "../components/graph/GraphEdgeDetails";
import { MemoryGraphCanvas } from "../components/graph/MemoryGraphCanvas";
import { useGraph } from "../hooks/useGraph";
import { getRelatedMemories } from "../services/retrievalService";
import { MEMORY_CATEGORIES, MEMORY_STATUSES, type MemoryCategory, type MemoryStatus } from "../types/memory";
import { RELATION_TYPES, type RelationType } from "../types/relation";
import type { RelatedMemoryItem } from "../types/retrieval";
import { classNames } from "../utils/formatters";

const CATEGORY_OPTIONS = [
  { value: "all", label: "All categories" },
  ...MEMORY_CATEGORIES.map((category) => ({ value: category, label: category })),
];

const STATUS_OPTIONS = [
  { value: "all", label: "All statuses" },
  ...MEMORY_STATUSES.map((status) => ({
    value: status,
    label: status.charAt(0).toUpperCase() + status.slice(1),
  })),
];

const RELATION_OPTIONS = [
  { value: "all", label: "All relationships" },
  ...RELATION_TYPES.map((type) => ({ value: type, label: type.replace(/_/g, " ").toLowerCase() })),
];

export function GraphPage() {
  const [category, setCategory] = useState<MemoryCategory | "all">("all");
  const [status, setStatus] = useState<MemoryStatus | "all">("all");
  const [relationType, setRelationType] = useState<RelationType | "all">("all");
  const [includeSemantic, setIncludeSemantic] = useState(true);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selectedEdgeId, setSelectedEdgeId] = useState<string | null>(null);
  const [apiRelated, setApiRelated] = useState<RelatedMemoryItem[] | null>(null);
  const navigate = useNavigate();

  const { graph, memories, isLoading, error } = useGraph({
    category,
    status,
    relationType,
    includeSemantic,
  });

  const selectedNode = useMemo(
    () => graph.nodes.find((node) => node.id === selectedId) ?? null,
    [graph.nodes, selectedId],
  );

  const selectedMemory = useMemo(() => {
    const memoryId = selectedNode?.data.memoryId;
    return memoryId ? memories.find((memory) => memory.memory_id === memoryId) : undefined;
  }, [selectedNode, memories]);

  const selectedEdge = useMemo(
    () => graph.edges.find((edge) => edge.id === selectedEdgeId) ?? null,
    [graph.edges, selectedEdgeId],
  );

  useEffect(() => {
    const memoryId = selectedMemory?.memory_id;
    if (!memoryId) {
      setApiRelated(null);
      return;
    }
    let cancelled = false;
    getRelatedMemories(memoryId, { limit: 10, includeSemantic })
      .then((response) => {
        if (!cancelled) setApiRelated(response.related);
      })
      .catch(() => {
        if (!cancelled) setApiRelated(null);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedMemory?.memory_id, includeSemantic]);

  const relatedNodes = useMemo(() => {
    if (apiRelated) {
      return apiRelated.map((item) => ({
        id: item.memory_id,
        label: item.value ?? item.memory_id,
        relation: item.suggested
          ? "related (suggested)"
          : item.relation_type.replace(/_/g, " ").toLowerCase(),
        suggested: item.suggested,
        similarity: item.similarity_score,
      }));
    }
    if (!selectedNode) return [];
    return graph.edges
      .filter((edge) => edge.source === selectedNode.id || edge.target === selectedNode.id)
      .map((edge) => {
        const otherId = edge.source === selectedNode.id ? edge.target : edge.source;
        const node = graph.nodes.find((item) => item.id === otherId);
        return {
          id: otherId,
          label: node?.data.label ?? otherId,
          relation: (edge.relation_type ?? edge.type).replace(/_/g, " ").toLowerCase(),
          suggested: edge.suggested,
          similarity: edge.similarity_score,
        };
      })
      .filter((item, index, all) => all.findIndex((entry) => entry.id === item.id) === index);
  }, [graph, selectedNode, apiRelated]);

  const suggestedCount = graph.edges.filter((edge) => edge.suggested).length;

  return (
    <PageContainer width="wide">
      <PageHeader
        title="Memory Graph"
        description="Visualize stored relationships and embedding-based suggestions. Stored links remain authoritative."
        actions={
          <>
            <Button variant="secondary" icon={<GitCompare className="h-4 w-4" />} onClick={() => navigate("/conflicts")}>
              Review conflicts
            </Button>
            <Button
              variant="secondary"
              icon={<Network className="h-4 w-4" />}
              onClick={() => {
                setSelectedId(null);
                setSelectedEdgeId(null);
              }}
            >
              Clear selection
            </Button>
          </>
        }
      />

      <div className="surface mt-4 flex flex-wrap items-center gap-2 p-2.5">
        <Select
          label="Category"
          hideLabel
          size="sm"
          className="min-w-[142px]"
          value={category}
          onChange={(value) => setCategory(value as MemoryCategory | "all")}
          options={CATEGORY_OPTIONS}
        />
        <Select
          label="Status"
          hideLabel
          size="sm"
          className="min-w-[128px]"
          value={status}
          onChange={(value) => setStatus(value as MemoryStatus | "all")}
          options={STATUS_OPTIONS}
        />
        <Select
          label="Relationship"
          hideLabel
          size="sm"
          className="min-w-[170px]"
          value={relationType}
          onChange={(value) => setRelationType(value as RelationType | "all")}
          options={RELATION_OPTIONS}
        />
        <button
          type="button"
          aria-pressed={includeSemantic}
          onClick={() => setIncludeSemantic((current) => !current)}
          className={classNames(
            "inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-[11px] transition-colors",
            includeSemantic
              ? "border-[#A78BFA]/40 bg-violet-soft text-violet"
              : "border-line bg-card text-muted hover:text-ink",
          )}
        >
          <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
          Semantic suggestions
        </button>
        <span className="ml-auto font-mono text-[10px] text-faint">
          {suggestedCount} suggested
        </span>
      </div>

      {error && (
        <div className="mt-2 rounded-card border border-danger/40 bg-danger-soft px-3 py-2 text-[12px] text-danger">
          {error}
        </div>
      )}

      <div className="mt-3 grid gap-3 xl:grid-cols-[minmax(0,1fr)_320px]">
        <div className="h-[560px] lg:h-[calc(100vh-260px)] lg:min-h-[560px]">
          {isLoading ? (
            <div className="surface flex h-full items-center justify-center">
              <LoadingState label="Projecting the memory graph…" />
            </div>
          ) : (
            <MemoryGraphCanvas
              graph={graph}
              selectedId={selectedId}
              onSelect={(id) => {
                setSelectedId(id);
                if (id) setSelectedEdgeId(null);
              }}
              onSelectEdge={setSelectedEdgeId}
            />
          )}
        </div>

        <div className="min-h-[320px] xl:h-[calc(100vh-260px)]">
          {selectedEdge ? (
            <GraphEdgeDetails
              edge={selectedEdge}
              graph={graph}
              onSelectNode={(id) => {
                setSelectedId(id);
                setSelectedEdgeId(null);
              }}
              onClose={() => setSelectedEdgeId(null)}
            />
          ) : selectedNode ? (
            <GraphDetailsPanel
              data={selectedNode.data}
              memory={selectedMemory}
              related={relatedNodes}
              onSelectNode={setSelectedId}
              onClose={() => setSelectedId(null)}
            />
          ) : (
            <div className="surface flex h-full flex-col items-center justify-center gap-2 p-6 text-center">
              <Network className="h-5 w-5 text-faint" aria-hidden="true" />
              <h2 className="text-[13px] font-medium text-ink">No node selected</h2>
              <p className="max-w-[220px] text-[12px] leading-5 text-muted">
                Select a node for its details or an edge for its relationship details.
              </p>
              <dl className="mt-3 w-full space-y-1.5 border-t border-line pt-3 text-left">
                <div className="flex justify-between text-[11px]">
                  <dt className="text-faint">Nodes</dt>
                  <dd className="font-mono text-muted">{graph.nodes.length}</dd>
                </div>
                <div className="flex justify-between text-[11px]">
                  <dt className="text-faint">Edges</dt>
                  <dd className="font-mono text-muted">{graph.edges.length}</dd>
                </div>
                <div className="flex justify-between text-[11px]">
                  <dt className="text-faint">Suggested links</dt>
                  <dd className="font-mono text-muted">{suggestedCount}</dd>
                </div>
                <div className="flex justify-between text-[11px]">
                  <dt className="text-faint">Unresolved conflicts</dt>
                  <dd className="font-mono text-muted">
                    {graph.nodes.filter((node) => node.data.kind === "conflict").length}
                  </dd>
                </div>
              </dl>
            </div>
          )}
        </div>
      </div>
    </PageContainer>
  );
}
