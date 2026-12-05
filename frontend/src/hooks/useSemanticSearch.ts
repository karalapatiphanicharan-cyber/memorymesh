import { useEffect, useState } from "react";
import { toErrorMessage } from "../services/api";
import { searchMemories } from "../services/retrievalService";
import type { MemoryCategory, MemoryStatus } from "../types/memory";
import type { RetrievalResult } from "../types/retrieval";

interface SemanticSearchOptions {
  query: string;
  category: MemoryCategory | "all";
  status: MemoryStatus | "all";
  enabled: boolean;
  topK?: number;
}

/** Debounced semantic search; results are relevance-ranked memories. */
export function useSemanticSearch({
  query,
  category,
  status,
  enabled,
  topK = 10,
}: SemanticSearchOptions) {
  const [results, setResults] = useState<RetrievalResult[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const trimmed = query.trim();
    if (!enabled || !trimmed) {
      setResults([]);
      setIsSearching(false);
      setError(null);
      return;
    }

    let cancelled = false;
    setIsSearching(true);
    const timer = setTimeout(() => {
      searchMemories({
        query: trimmed,
        top_k: topK,
        category: category === "all" ? null : category,
        status: status === "all" ? null : status,
        temporal_mode: "ALL",
      })
        .then((response) => {
          if (cancelled) return;
          setResults(response.results);
          setError(null);
        })
        .catch((cause) => {
          if (!cancelled) setError(toErrorMessage(cause));
        })
        .finally(() => {
          if (!cancelled) setIsSearching(false);
        });
    }, 300);

    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [query, category, status, enabled, topK]);

  return { results, isSearching, error };
}
