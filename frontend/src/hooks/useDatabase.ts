import { useEffect, useSyncExternalStore } from "react";
import {
  getDatabase,
  subscribeDatabase,
  type WorkspaceData,
} from "../services/store";
import { ensureWorkspace, loadWorkspace } from "../services/workspaceService";

/**
 * Subscribes a component to the API-backed workspace cache.
 *
 * The first mount loads every collection; `reload` retries after a network or
 * backend failure.
 */
export function useDatabase(): {
  db: WorkspaceData;
  isLoading: boolean;
  error: string | null;
  reload: () => Promise<void>;
} {
  const db = useSyncExternalStore(subscribeDatabase, getDatabase, getDatabase);

  useEffect(() => {
    ensureWorkspace();
  }, []);

  return {
    db,
    isLoading: !db.isLoaded,
    error: db.error,
    reload: loadWorkspace,
  };
}
