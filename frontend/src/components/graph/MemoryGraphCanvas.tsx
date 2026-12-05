import {
  Background,
  BackgroundVariant,
  Controls,
  MarkerType,
  MiniMap,
  Position,
  ReactFlow,
  ReactFlowProvider,
  type Edge,
  type NodeMouseHandler,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { useMemo, useState } from "react";
import type { GraphFlowData, GraphFlowNode, GraphResponse } from "../../types/api";
import type { RelationType } from "../../types/relation";
import { RELATION_STYLE } from "../../utils/graphUtils";
import { ConflictNode } from "./ConflictNode";
import { EntityNode } from "./EntityNode";
import { GraphLegend } from "./GraphLegend";
import { GraphToolbar } from "./GraphToolbar";
import { MemoryNode } from "./MemoryNode";

const nodeTypes = {
  entity: EntityNode,
  memory: MemoryNode,
  conflict: ConflictNode,
};

const INITIAL_SIZE: Record<GraphFlowData["kind"], { width: number; height: number }> = {
  entity: { width: 168, height: 84 },
  memory: { width: 246, height: 104 },
  conflict: { width: 190, height: 96 },
};

function toNodes(graph: GraphResponse): GraphFlowNode[] {
  return graph.nodes.map((node) => {
    const size = INITIAL_SIZE[node.data.kind] ?? INITIAL_SIZE.memory;
    return {
      id: node.id,
      type: node.data.kind,
      position: node.position,
      data: node.data as GraphFlowData,
      // Report a size and handle geometry up front: React Flow renders nodes
      // hidden and skips edges until a node has dimensions and handles. Its own
      // measurement pass then refines these values.
      initialWidth: size.width,
      initialHeight: size.height,
      measured: { width: size.width, height: size.height },
      handles: [
        {
          type: "target" as const,
          position: Position.Left,
          x: 0,
          y: size.height / 2,
          width: 6,
          height: 6,
        },
        {
          type: "source" as const,
          position: Position.Right,
          x: size.width,
          y: size.height / 2,
          width: 6,
          height: 6,
        },
      ],
    };
  });
}

function toEdges(graph: GraphResponse): Edge[] {
  return graph.edges.map((edge) => {
    const relation = edge.type as RelationType;
    const style = RELATION_STYLE[relation] ?? RELATION_STYLE.RELATED_TO;
    const isEntityLink = edge.id.startsWith("link_");
    const suggested = Boolean(edge.suggested);
    const color = suggested ? "#A78BFA" : style.color;

    return {
      id: edge.id,
      source: edge.source,
      target: edge.target,
      type: "smoothstep",
      label: isEntityLink ? undefined : edge.label || undefined,
      labelStyle: { fill: suggested ? "#A78BFA" : "#929BA8", fontSize: 9 },
      labelBgStyle: { fill: "#151A21", fillOpacity: 0.92 },
      labelBgPadding: [4, 2],
      labelBgBorderRadius: 3,
      style: {
        stroke: isEntityLink ? "#2B3340" : color,
        strokeWidth: isEntityLink ? 1 : suggested ? 1.1 : 1.4,
        strokeDasharray: suggested ? "3 5" : style.dashed ? "4 4" : undefined,
        opacity: isEntityLink ? 0.6 : suggested ? 0.8 : 0.95,
      },
      markerEnd: isEntityLink
        ? undefined
        : { type: MarkerType.ArrowClosed, color, width: 14, height: 14 },
    };
  });
}

interface MemoryGraphCanvasProps {
  graph: GraphResponse;
  selectedId: string | null;
  onSelect: (nodeId: string | null) => void;
  onSelectEdge?: (edgeId: string | null) => void;
}

function Canvas({ graph, onSelect, onSelectEdge }: MemoryGraphCanvasProps) {
  const initialNodes = useMemo(() => toNodes(graph), [graph]);
  const initialEdges = useMemo(() => toEdges(graph), [graph]);
  const [searchMissed, setSearchMissed] = useState(false);

  // Selection is owned by React Flow (`onNodesChange`). Writing nodes back after
  // mount would discard the measurements React Flow stores internally and leave
  // the canvas hidden, so refreshed graph data remounts the canvas instead.

  const handleNodeClick: NodeMouseHandler<GraphFlowNode> = (_event, node) => {
    onSelect(node.id);
    onSelectEdge?.(null);
  };

  return (
    <div className="relative h-full w-full overflow-hidden rounded-card border border-line bg-canvas">
      <GraphToolbar onSelectNode={onSelect} onSearchResult={(found) => setSearchMissed(!found)} />
      {searchMissed && (
        <p
          role="status"
          className="pointer-events-none absolute left-3 top-14 z-10 rounded border border-line bg-raised px-2 py-1 text-[11px] text-warning"
        >
          No node matches that search.
        </p>
      )}
      <GraphLegend />

      <ReactFlow<GraphFlowNode, Edge>
        defaultNodes={initialNodes}
        defaultEdges={initialEdges}
        nodeTypes={nodeTypes}
        onNodeClick={handleNodeClick}
        onEdgeClick={(_event, edge) => {
          onSelect(null);
          onSelectEdge?.(edge.id);
        }}
        onPaneClick={() => {
          onSelect(null);
          onSelectEdge?.(null);
        }}
        fitView
        fitViewOptions={{ padding: 0.14, maxZoom: 0.9 }}
        minZoom={0.15}
        maxZoom={1.6}
        nodesConnectable={false}
        elementsSelectable
        colorMode="dark"
      >
        <Background variant={BackgroundVariant.Dots} gap={22} size={1} color="#222A35" />
        <MiniMap
          pannable
          zoomable
          maskColor="rgba(11, 13, 16, 0.72)"
          nodeColor={(node) => {
            const data = node.data as GraphFlowData;
            if (data.kind === "conflict") return "#F59E0B";
            if (data.kind === "entity") return "#3A4350";
            if (data.status === "historical") return "#4A5563";
            if (data.status === "archived") return "#333C48";
            return "#8B9CFB";
          }}
          style={{ backgroundColor: "#101318", border: "1px solid #252C36" }}
        />
        <Controls showInteractive={false} position="bottom-right" />
      </ReactFlow>
    </div>
  );
}

export function MemoryGraphCanvas(props: MemoryGraphCanvasProps) {
  const { graph } = props;
  const signature = useMemo(
    () =>
      [
        graph.nodes.map((node) => `${node.id}:${node.data.status}:${node.data.value}`).join("|"),
        graph.edges.map((edge) => `${edge.id}:${edge.suggested ? 1 : 0}`).join("|"),
      ].join("::"),
    [graph],
  );

  return (
    <ReactFlowProvider>
      <Canvas key={signature} {...props} />
    </ReactFlowProvider>
  );
}
