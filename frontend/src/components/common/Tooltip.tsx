import type { ReactNode } from "react";
import { classNames } from "../../utils/formatters";

interface TooltipProps {
  content: string;
  children: ReactNode;
  side?: "right" | "top";
  className?: string;
}

/** Lightweight CSS tooltip — used by the collapsed sidebar. */
export function Tooltip({ content, children, side = "right", className }: TooltipProps) {
  return (
    <span className={classNames("group/tooltip relative inline-flex", className)}>
      {children}
      <span
        role="tooltip"
        className={classNames(
          "pointer-events-none absolute z-50 whitespace-nowrap rounded-md border border-line-strong bg-raised px-2 py-1",
          "text-[11px] font-medium text-ink opacity-0 shadow-pop transition-opacity duration-150",
          "group-hover/tooltip:opacity-100 group-focus-within/tooltip:opacity-100",
          side === "right"
            ? "left-full top-1/2 ml-3 -translate-y-1/2"
            : "bottom-full left-1/2 mb-2 -translate-x-1/2",
        )}
      >
        {content}
      </span>
    </span>
  );
}
