export type EventType =
  | "CREATED"
  | "UPDATED"
  | "REPLACED"
  | "CONFLICT_DETECTED"
  | "CONFLICT_RESOLVED"
  | "ARCHIVED";

export interface MemoryEvent {
  event_id: string;
  memory_id: string;
  event_type: EventType;
  previous_value: string | null;
  new_value: string | null;
  timestamp: string;
  explanation: string;
  source: string;
}

export const EVENT_LABELS: Record<EventType, string> = {
  CREATED: "Created",
  UPDATED: "Updated",
  REPLACED: "Replaced",
  CONFLICT_DETECTED: "Conflict detected",
  CONFLICT_RESOLVED: "Conflict resolved",
  ARCHIVED: "Archived",
};
