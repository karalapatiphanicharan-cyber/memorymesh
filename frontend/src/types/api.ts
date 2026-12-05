import type { Node } from "@xyflow/react";

/** Shape returned by the FastAPI error envelope. */
export interface ApiError {
  code: string;
  message: string;
  details?: Record<string, unknown>;
}

export interface GraphNodeData {
  kind: "entity" | "memory" | "conflict";
  label: string;
  attribute: string;
  value: string;
  status: string;
  category: string;
  confidence: number;
  memoryId?: string;
  conflictId?: string;
  updatedAt?: string;
}

export interface GraphResponse {
  nodes: Array<{
    id: string;
    data: GraphNodeData;
    position: { x: number; y: number };
  }>;
  edges: Array<{
    id: string;
    source: string;
    target: string;
    type: string;
    label: string;
    relation_type?: string;
    suggested?: boolean;
    similarity_score?: number | null;
  }>;
}

/** React Flow node data/type used by the graph canvas and its custom nodes. */
export type GraphFlowData = GraphNodeData & Record<string, unknown>;
export type GraphFlowNode = Node<GraphFlowData, "entity" | "memory" | "conflict">;
