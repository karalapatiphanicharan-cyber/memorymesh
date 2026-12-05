import { AlertTriangle, RefreshCw, ServerCrash } from "lucide-react";
import { useSystemStatus } from "../../hooks/useSystemStatus";

/**
 * Communicates the actual active mode reported by the backend.
 * A full system shows nothing; degraded or offline systems are explicit.
 */
export function SystemStatusBanner() {
  const { status, error, reload } = useSystemStatus();

  if (error) {
    return (
      <div
        role="status"
        className="flex flex-wrap items-center gap-2 border-b border-danger/40 bg-danger-soft px-4 py-2 text-[12px] text-danger sm:px-6"
      >
        <ServerCrash className="h-4 w-4 shrink-0" aria-hidden="true" />
        <span>System status could not be checked. Features may be unavailable.</span>
        <button
          type="button"
          onClick={reload}
          className="inline-flex items-center gap-1 underline underline-offset-2 hover:text-ink"
        >
          <RefreshCw className="h-3 w-3" aria-hidden="true" />
          Retry
        </button>
      </div>
    );
  }

  if (!status || status.mode === "full") return null;

  const offline = status.mode === "offline";
  return (
    <div
      role="status"
      className={
        offline
          ? "flex flex-wrap items-center gap-2 border-b border-danger/40 bg-danger-soft px-4 py-2 text-[12px] text-danger sm:px-6"
          : "flex flex-wrap items-center gap-2 border-b border-warning/40 bg-warning-soft px-4 py-2 text-[12px] text-warning sm:px-6"
      }
    >
      <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
      <span className="font-medium">{offline ? "Offline" : "Degraded mode"}</span>
      <span className="text-ink/80">
        {status.degraded_reasons.join(" ") ||
          "Some AI capabilities are unavailable; core memory management remains active."}
      </span>
      <button
        type="button"
        onClick={reload}
        className="ml-auto inline-flex items-center gap-1 underline underline-offset-2 hover:text-ink"
      >
        <RefreshCw className="h-3 w-3" aria-hidden="true" />
        Recheck
      </button>
    </div>
  );
}
