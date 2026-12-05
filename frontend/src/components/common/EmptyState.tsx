import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { classNames } from "../../utils/formatters";

interface EmptyStateProps {
  title: string;
  description: string;
  icon?: LucideIcon;
  action?: ReactNode;
  compact?: boolean;
  className?: string;
}

export function EmptyState({
  title,
  description,
  icon: Icon,
  action,
  compact = false,
  className,
}: EmptyStateProps) {
  return (
    <div
      className={classNames(
        "flex flex-col items-center justify-center rounded-card border border-dashed border-line bg-card text-center",
        compact ? "gap-2 px-5 py-8" : "gap-3 px-6 py-14",
        className,
      )}
    >
      {Icon ? (
        <div className="flex h-10 w-10 items-center justify-center rounded-full border border-line bg-surface text-faint">
          <Icon className="h-5 w-5" aria-hidden="true" />
        </div>
      ) : (
        <img src="/images/empty-state.svg" alt="" className="h-16 w-16 opacity-80" aria-hidden="true" />
      )}
      <div className="space-y-1">
        <h3 className="text-sm font-medium text-ink">{title}</h3>
        <p className="mx-auto max-w-sm text-[13px] leading-5 text-muted">{description}</p>
      </div>
      {action && <div className="mt-1">{action}</div>}
    </div>
  );
}
