import type { MemoryStatus } from "../../types/memory";
import { classNames } from "../../utils/formatters";
import { STATUS_META } from "../../utils/memoryUtils";

interface MemoryStatusBadgeProps {
  status: MemoryStatus;
  className?: string;
  withDot?: boolean;
}

export function MemoryStatusBadge({ status, className, withDot = true }: MemoryStatusBadgeProps) {
  const meta = STATUS_META[status];

  return (
    <span
      className={classNames(
        "inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[11px] font-medium leading-5",
        meta.badge,
        className,
      )}
    >
      {withDot && <span className={classNames("h-1.5 w-1.5 rounded-full", meta.dot)} aria-hidden="true" />}
      {meta.label}
    </span>
  );
}
