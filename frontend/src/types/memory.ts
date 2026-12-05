export type MemoryCategory =
  | "Education"
  | "Skills"
  | "Work"
  | "Projects"
  | "Preferences"
  | "Personal"
  | "Goals"
  | "Interests"
  | "Technology"
  | "Other";

export type MemoryStatus = "current" | "historical" | "disputed" | "archived";

export const MEMORY_SOURCES = ["Conversation", "Manual entry", "Document import"] as const;

export type MemorySource = (typeof MEMORY_SOURCES)[number];

export interface Memory {
  memory_id: string;
  subject: string;
  attribute: string;
  value: string;
  category: MemoryCategory;
  context: string;
  confidence: number;
  source: string;
  valid_from: string | null;
  valid_to: string | null;
  created_at: string;
  updated_at: string;
  status: MemoryStatus;
}

/** Payload accepted by the create/edit form. */
export interface MemoryInput {
  subject: string;
  attribute: string;
  value: string;
  category: MemoryCategory;
  context: string;
  confidence: number;
  source: MemorySource;
  status: MemoryStatus;
}

export interface MemoryFilters {
  query: string;
  category: MemoryCategory | "all";
  status: MemoryStatus | "all";
  source: string;
  dateFrom: string;
  dateTo: string;
}

export const MEMORY_CATEGORIES: MemoryCategory[] = [
  "Education",
  "Skills",
  "Work",
  "Projects",
  "Preferences",
  "Personal",
  "Goals",
  "Interests",
  "Technology",
  "Other",
];

export const MEMORY_STATUSES: MemoryStatus[] = [
  "current",
  "historical",
  "disputed",
  "archived",
];

export const EMPTY_FILTERS: MemoryFilters = {
  query: "",
  category: "all",
  status: "all",
  source: "all",
  dateFrom: "",
  dateTo: "",
};
