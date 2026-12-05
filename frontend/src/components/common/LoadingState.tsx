import { Loader2 } from "lucide-react";
import { classNames } from "../../utils/formatters";

interface LoadingStateProps {
  label?: string;
  variant?: "spinner" | "rows";
  rows?: number;
  className?: string;
}

export function LoadingState({
  label = "Loading…",
  variant = "spinner",
  rows = 5,
  className,
}: LoadingStateProps) {
  if (variant === "spinner") {
    return (
      <div
        role="status"
        aria-live="polite"
        className={classNames("flex items-center justify-center gap-2.5 py-14 text-[13px] text-muted", className)}
      >
        <Loader2 className="h-4 w-4 animate-spin text-accent" aria-hidden="true" />
        {label}
      </div>
    );
  }

  return (
    <div role="status" aria-live="polite" aria-label={label} className={classNames("space-y-2", className)}>
      {Array.from({ length: rows }).map((_, index) => (
        <div
          key={index}
          className="h-12 animate-pulse rounded-md border border-line bg-card"
          style={{ animationDelay: `${index * 60}ms` }}
        />
      ))}
    </div>
  );
}
