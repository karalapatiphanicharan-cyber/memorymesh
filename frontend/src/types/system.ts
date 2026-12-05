export interface CapabilityMap {
  memory_crud: boolean;
  exact_search: boolean;
  semantic_search: boolean;
  ai_extraction: boolean;
  llm_answers: boolean;
  chat_proposals: boolean;
  conversations: boolean;
  graph: boolean;
}

export interface SystemStatus {
  api: {
    status: string;
    version: string;
    environment: string;
    docs_enabled: boolean;
  };
  mode: "full" | "degraded" | "offline";
  degraded_reasons: string[];
  database: {
    connected: boolean;
    database: string;
    latency_ms: number | null;
    counts: { memories: number | null; conversations: number | null };
  };
  embeddings: {
    available: boolean;
    status: string;
    detail: string;
    model_name: string;
    device: string;
    loaded: boolean;
    dimension: number | null;
  };
  llm: {
    available: boolean;
    provider: string;
    configured_provider: string;
    model: string;
    fallback_available: boolean;
    detail: string;
  };
  capabilities: CapabilityMap;
  timestamp: string;
}
