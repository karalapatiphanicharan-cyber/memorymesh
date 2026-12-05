import type { AnalyticsOverview } from "../types/analytics";
import type { MemoryConflict } from "../types/conflict";
import type { MemoryEvent } from "../types/event";
import type { Memory } from "../types/memory";
import type { Conversation, Message } from "../types/message";
import type { MemoryRelation } from "../types/relation";

/**
 * Single client-side cache for server data.
 *
 * The backend is the source of truth; this store exists so every page reads the
 * same snapshot (counts, graph, timeline and dashboard can never disagree) and
 * so mutations can refresh the workspace once. Server-backed chat sessions live
 * in `useChatSession`; the store only serves the legacy local capture flow.
 */
export interface WorkspaceData {
  memories: Memory[];
  relations: MemoryRelation[];
  conflicts: MemoryConflict[];
  events: MemoryEvent[];
  analytics: AnalyticsOverview | null;
  messages: Message[];
  conversation: Conversation;
  isLoading: boolean;
  isLoaded: boolean;
  error: string | null;
}

export function createId(prefix: string): string {
  return `${prefix}_${Math.random().toString(36).slice(2, 10).toUpperCase()}`;
}

function emptyConversation(): Conversation {
  return {
    conversation_id: createId("conv"),
    title: "New conversation",
    started_at: new Date().toISOString(),
    message_count: 0,
  };
}

let database: WorkspaceData = {
  memories: [],
  relations: [],
  conflicts: [],
  events: [],
  analytics: null,
  messages: [],
  conversation: emptyConversation(),
  isLoading: false,
  isLoaded: false,
  error: null,
};

const listeners = new Set<() => void>();

function notify(): void {
  for (const listener of listeners) listener();
}

export function getDatabase(): WorkspaceData {
  return database;
}

export function subscribeDatabase(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function patchDatabase(patch: Partial<WorkspaceData>): void {
  database = { ...database, ...patch };
  notify();
}

export function writeDatabase(
  updater: (current: WorkspaceData) => WorkspaceData,
): void {
  database = updater(database);
  notify();
}
