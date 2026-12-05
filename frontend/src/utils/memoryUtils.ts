import type { Memory, MemoryCategory, MemoryStatus } from "../types/memory";
import type { MemoryRelation } from "../types/relation";

interface StatusMeta {
  label: string;
  dot: string;
  text: string;
  badge: string;
  description: string;
}

export const STATUS_META: Record<MemoryStatus, StatusMeta> = {
  current: {
    label: "Current",
    dot: "bg-success",
    text: "text-success",
    badge: "border-success-soft bg-success-soft text-success",
    description: "Valid now and returned by default retrieval.",
  },
  historical: {
    label: "Historical",
    dot: "bg-muted",
    text: "text-muted",
    badge: "border-line bg-surface text-muted",
    description: "Closed interval, retained for history and audit.",
  },
  disputed: {
    label: "Disputed",
    dot: "bg-warning",
    text: "text-warning",
    badge: "border-warning-soft bg-warning-soft text-warning",
    description: "Conflicting assertion awaiting a decision.",
  },
  archived: {
    label: "Archived",
    dot: "bg-faint",
    text: "text-faint",
    badge: "border-line bg-surface text-faint",
    description: "Excluded from retrieval, kept for the record.",
  },
};

export const CATEGORY_COLORS: Record<MemoryCategory, string> = {
  Education: "#8B9CFB",
  Skills: "#38BDF8",
  Work: "#22C55E",
  Projects: "#A78BFA",
  Preferences: "#F59E0B",
  Personal: "#2DD4BF",
  Goals: "#F472B6",
  Interests: "#FB923C",
  Technology: "#22D3EE",
  Other: "#94A3B8",
};

export const STATUS_COLORS: Record<MemoryStatus, string> = {
  current: "#22C55E",
  historical: "#929BA8",
  disputed: "#F59E0B",
  archived: "#667080",
};

export const CATEGORY_ACCENTS: Record<MemoryCategory, string> = {
  Education: "bg-[#8B9CFB]",
  Skills: "bg-[#38BDF8]",
  Work: "bg-[#22C55E]",
  Projects: "bg-[#A78BFA]",
  Preferences: "bg-[#F59E0B]",
  Personal: "bg-[#2DD4BF]",
  Goals: "bg-[#F472B6]",
  Interests: "bg-[#FB923C]",
  Technology: "bg-[#22D3EE]",
  Other: "bg-[#94A3B8]",
};

export function confidenceTone(confidence: number): string {
  if (confidence >= 0.85) return "text-success";
  if (confidence >= 0.65) return "text-warning";
  return "text-danger";
}

export function relatedMemories(memoryId: string, relations: MemoryRelation[]): string[] {
  const ids = new Set<string>();
  for (const relation of relations) {
    if (relation.source_memory_id === memoryId) ids.add(relation.target_memory_id);
    if (relation.target_memory_id === memoryId) ids.add(relation.source_memory_id);
  }
  return [...ids];
}

export function uniqueSubjects(memories: Memory[]): string[] {
  return [...new Set(memories.map((memory) => memory.subject))].sort();
}

export function relativeTimeLabel(value: string | null): string {
  return value ?? "open interval";
}
