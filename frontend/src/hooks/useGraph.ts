import { useEffect, useState } from "react";
import { getMemoryGraph, type GraphQuery } from "../services/graphService";
import { toErrorMessage } from "../services/api";
import type { GraphResponse } from "../types/api";
import { useDatabase } from "./useDatabase";

const EMPTY_GRAPH: GraphResponse = { nodes: [], edges: [] };

export function useGraph(query: GraphQuery = {}) {
  const { db, isLoading } = useDatabase();
  const [graph, setGraph] = useState<GraphResponse>(EMPTY_GRAPH);
  const [error, setError] = useState<string | null>(null);
  const [isRefreshing, setIsRefreshing] = useState(false);

  const signature = JSON.stringify(query);

  useEffect(() => {
    if (!db.isLoaded) return;
    let cancelled = false;
    setIsRefreshing(true);

    getMemoryGraph(query)
      .then((result) => {
        if (!cancelled) {
          setGraph(result);
          setError(null);
        }
      })
      .catch((cause) => {
        if (!cancelled) setError(toErrorMessage(cause));
      })
      .finally(() => {
        if (!cancelled) setIsRefreshing(false);
      });

    return () => {
      cancelled = true;
    };
    // `signature` captures every filter; db changes refresh the projection.
  }, [db.isLoaded, db.memories, db.conflicts, signature]);

  return {
    graph,
    memories: db.memories,
    relations: db.relations,
    conflicts: db.conflicts,
    isLoading: isLoading || isRefreshing,
    error,
  };
}
