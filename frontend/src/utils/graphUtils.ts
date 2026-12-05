import type { GraphResponse, GraphNodeData } from "../types/api";
import type { MemoryConflict } from "../types/conflict";
import type { Memory } from "../types/memory";
import type { MemoryRelation, RelationType } from "../types/relation";
import { pluralize } from "./formatters";

export const RELATION_STYLE: Record<
  RelationType,
  { color: string; dashed: boolean; label: string }
> = {
  RELATED_TO: { color: "#3A4350", dashed: false, label: "Related" },
  SUPERSEDES: { color: "#F59E0B", dashed: false, label: "Supersedes" },
  CONTRADICTS: { color: "#EF4444", dashed: true, label: "Contradicts" },
  DERIVED_FROM: { color: "#A78BFA", dashed: false, label: "Derived from" },
  UPDATES: { color: "#38BDF8", dashed: true, label: "Updates" },
};

const COLUMN_GAP = 340;
const ROW_GAP = 118;

interface Point {
  x: number;
  y: number;
}

/**
 * Deterministic layered layout: entities on the left, then current, historical
 * and finally disputed/archived memories. Two current columns keep the canvas
 * readable instead of a single very tall stack.
 */
function layoutPositions(memories: Memory[]): Map<string, Point> {
  const positions = new Map<string, Point>();
  const subjects = [...new Set(memories.map((memory) => memory.subject))];

  subjects.forEach((subject, index) => {
    positions.set(`entity_${subject}`, { x: 0, y: index * 220 });
  });

  const current = memories.filter((memory) => memory.status === "current");
  current.forEach((memory, index) => {
    positions.set(memory.memory_id, {
      x: COLUMN_GAP + (index % 2) * 300,
      y: Math.floor(index / 2) * ROW_GAP,
    });
  });

  const historical = memories.filter((memory) => memory.status === "historical");
  historical.forEach((memory, index) => {
    positions.set(memory.memory_id, {
      x: COLUMN_GAP + 2 * 300,
      y: index * ROW_GAP,
    });
  });

  const inactive = memories.filter(
    (memory) => memory.status === "disputed" || memory.status === "archived",
  );
  inactive.forEach((memory, index) => {
    positions.set(memory.memory_id, {
      x: COLUMN_GAP + 3 * 300,
      y: index * ROW_GAP,
    });
  });

  return positions;
}

export function buildGraphResponse(
  memories: Memory[],
  relations: MemoryRelation[],
  conflicts: MemoryConflict[],
): GraphResponse {
  const positions = layoutPositions(memories);
  const nodes: GraphResponse["nodes"] = [];
  const edges: GraphResponse["edges"] = [];

  const subjects = [...new Set(memories.map((memory) => memory.subject))];
  subjects.forEach((subject) => {
    const position = positions.get(`entity_${subject}`) ?? { x: 0, y: 0 };
    nodes.push({
      id: `entity_${subject}`,
      position,
      data: {
        kind: "entity",
        label: subject,
        attribute: "Entity",
        value: (() => {
          const count = memories.filter((memory) => memory.subject === subject).length;
          return `${count} ${pluralize(count, "memory", "memories")}`;
        })(),
        status: "entity",
        category: "Entity",
        confidence: 1,
      },
    });
  });

  memories.forEach((memory) => {
    const data: GraphNodeData = {
      kind: "memory",
      label: `${memory.subject} · ${memory.attribute}`,
      attribute: memory.attribute,
      value: memory.value,
      status: memory.status,
      category: memory.category,
      confidence: memory.confidence,
      memoryId: memory.memory_id,
      updatedAt: memory.updated_at,
    };
    nodes.push({
      id: memory.memory_id,
      position: positions.get(memory.memory_id) ?? { x: 0, y: 0 },
      data,
    });

    edges.push({
      id: `link_${memory.memory_id}`,
      source: `entity_${memory.subject}`,
      target: memory.memory_id,
      type: "RELATED_TO",
      label: "",
    });
  });

  relations.forEach((relation) => {
    const style = RELATION_STYLE[relation.relation_type];
    edges.push({
      id: relation.relation_id,
      source: relation.source_memory_id,
      target: relation.target_memory_id,
      type: relation.relation_type,
      label: style.label,
    });
  });

  conflicts
    .filter((conflict) => conflict.status === "pending" || conflict.status === "disputed")
    .forEach((conflict, index) => {
      const nodeId = `conflict_${conflict.conflict_id}`;
      nodes.push({
        id: nodeId,
        position: { x: COLUMN_GAP + 3 * 300, y: 260 + index * 150 },
        data: {
          kind: "conflict",
          label: `Conflict · ${conflict.conflict_type}`,
          attribute: conflict.conflict_type,
          value: conflict.suggested_action,
          status: conflict.status,
          category: "Conflict",
          confidence: conflict.confidence,
          conflictId: conflict.conflict_id,
        },
      });
      edges.push({
        id: `cf_edge_old_${conflict.conflict_id}`,
        source: conflict.old_memory_id,
        target: nodeId,
        type: "CONTRADICTS",
        label: "Conflicts",
      });
      edges.push({
        id: `cf_edge_new_${conflict.conflict_id}`,
        source: nodeId,
        target: conflict.new_memory_id,
        type: "CONTRADICTS",
        label: "",
      });
    });

  const known = new Set(nodes.map((node) => node.id));
  return {
    nodes,
    edges: edges.filter((edge) => known.has(edge.source) && known.has(edge.target)),
  };
}
