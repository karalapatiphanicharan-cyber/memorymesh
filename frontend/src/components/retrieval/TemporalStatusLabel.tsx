import { Clock3, History } from "lucide-react";
import type { RetrievalValidity } from "../../types/retrieval";

interface TemporalStatusLabelProps {
  validity?: RetrievalValidity | null;
  status?: string | null;
}

/** Distinguishes currently-valid facts from historical or unknown intervals. */
export function TemporalStatusLabel({ validity, status }: TemporalStatusLabelProps) {
  const historical = validity?.is_historical ?? status === "historical";
  const unknown = !validity?.known;
  const label = historical ? "Historical" : unknown ? "Validity unknown" : "Current";

  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] ${
        historical
          ? "border-line bg-surface text-muted"
          : unknown
            ? "border-line bg-surface text-faint"
            : "border-success-soft bg-success-soft text-success"
      }`}
      title={
        historical
          ? `Valid ${validity?.valid_from ?? "unknown"} → ${validity?.valid_to ?? "unknown"}`
          : unknown
            ? "No validity dates are stored for this memory."
            : "This memory is valid now."
      }
    >
      {historical ? (
        <History className="h-3 w-3" aria-hidden="true" />
      ) : (
        <Clock3 className="h-3 w-3" aria-hidden="true" />
      )}
      {label}
    </span>
  );
}
