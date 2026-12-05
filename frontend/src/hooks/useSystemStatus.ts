import { useCallback, useEffect, useState } from "react";
import { toErrorMessage } from "../services/api";
import { getSystemStatus } from "../services/systemService";
import type { SystemStatus } from "../types/system";

export function useSystemStatus(): {
  status: SystemStatus | null;
  isLoading: boolean;
  error: string | null;
  reload: () => void;
} {
  const [status, setStatus] = useState<SystemStatus | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [nonce, setNonce] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setIsLoading(true);
    getSystemStatus()
      .then((next) => {
        if (cancelled) return;
        setStatus(next);
        setError(null);
      })
      .catch((cause) => {
        if (cancelled) return;
        setError(toErrorMessage(cause));
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [nonce]);

  const reload = useCallback(() => setNonce((value) => value + 1), []);
  return { status, isLoading, error, reload };
}
