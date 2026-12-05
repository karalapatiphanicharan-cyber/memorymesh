import { Maximize2, Minus, Plus, Search } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useReactFlow } from "@xyflow/react";
import { IconButton } from "../common/IconButton";
import type { GraphFlowNode } from "../../types/api";

interface GraphToolbarProps {
  onSelectNode: (nodeId: string) => void;
  onSearchResult: (found: boolean) => void;
}

export function GraphToolbar({ onSelectNode, onSearchResult }: GraphToolbarProps) {
  const { zoomIn, zoomOut, fitView, getNodes } = useReactFlow<GraphFlowNode>();
  const [query, setQuery] = useState("");

  const handleSearch = (event: FormEvent) => {
    event.preventDefault();
    const needle = query.trim().toLowerCase();
    if (!needle) return;

    const match = getNodes().find((node) => {
      const data = node.data;
      return `${data.label} ${data.value} ${data.attribute}`.toLowerCase().includes(needle);
    });

    if (match) {
      onSelectNode(match.id);
      fitView({ nodes: [{ id: match.id }], duration: 500, padding: 1.6 });
      onSearchResult(true);
    } else {
      onSearchResult(false);
    }
  };

  return (
    <div className="pointer-events-auto absolute left-3 top-3 z-10 flex w-[calc(100%-1.5rem)] max-w-[320px] items-center gap-1.5 rounded-md border border-line-strong bg-card p-1.5 shadow-card">
      <form onSubmit={handleSearch} className="relative flex-1">
        <Search className="pointer-events-none absolute left-2 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-faint" aria-hidden="true" />
        <input
          value={query}
          onChange={(event) => {
            setQuery(event.target.value);
            onSearchResult(false);
          }}
          placeholder="Find a node…"
          aria-label="Search graph nodes"
          className="h-7 w-full rounded border border-transparent bg-surface pl-7 pr-2 text-[12px] text-ink placeholder:text-faint focus:border-line-strong focus:outline-none"
        />
      </form>
      <div className="flex items-center gap-0.5 border-l border-line pl-1">
        <IconButton label="Zoom out" size="sm" onClick={() => zoomOut({ duration: 200 })} icon={<Minus className="h-3.5 w-3.5" />} />
        <IconButton label="Zoom in" size="sm" onClick={() => zoomIn({ duration: 200 })} icon={<Plus className="h-3.5 w-3.5" />} />
        <IconButton
          label="Fit view"
          size="sm"
          onClick={() => fitView({ duration: 400, padding: 0.16 })}
          icon={<Maximize2 className="h-3.5 w-3.5" />}
        />
      </div>
    </div>
  );
}
