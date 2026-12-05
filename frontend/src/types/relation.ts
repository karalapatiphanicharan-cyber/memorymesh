export type RelationType =
  | "RELATED_TO"
  | "SUPERSEDES"
  | "CONTRADICTS"
  | "DERIVED_FROM"
  | "UPDATES";

export const RELATION_TYPES: RelationType[] = [
  "RELATED_TO",
  "SUPERSEDES",
  "CONTRADICTS",
  "DERIVED_FROM",
  "UPDATES",
];

export interface MemoryRelation {
  relation_id: string;
  source_memory_id: string;
  target_memory_id: string;
  relation_type: RelationType;
}

export const RELATION_LABELS: Record<RelationType, string> = {
  RELATED_TO: "Related to",
  SUPERSEDES: "Supersedes",
  CONTRADICTS: "Contradicts",
  DERIVED_FROM: "Derived from",
  UPDATES: "Updates",
};
