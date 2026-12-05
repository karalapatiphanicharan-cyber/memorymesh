import { classNames } from "../../utils/formatters";

export interface TabItem {
  id: string;
  label: string;
  count?: number;
}

interface TabsProps {
  items: TabItem[];
  value: string;
  onChange: (id: string) => void;
  variant?: "underline" | "pill";
  className?: string;
  ariaLabel?: string;
}

export function Tabs({
  items,
  value,
  onChange,
  variant = "underline",
  className,
  ariaLabel = "Tabs",
}: TabsProps) {
  return (
    <div
      role="tablist"
      aria-label={ariaLabel}
      className={classNames(
        "flex items-center gap-1 overflow-x-auto no-scrollbar",
        variant === "underline" && "border-b border-line",
        className,
      )}
    >
      {items.map((item) => {
        const active = item.id === value;
        return (
          <button
            key={item.id}
            role="tab"
            type="button"
            aria-selected={active}
            onClick={() => onChange(item.id)}
            className={classNames(
              "relative inline-flex shrink-0 items-center gap-2 whitespace-nowrap text-[13px] transition-colors",
              variant === "underline"
                ? classNames(
                    "-mb-px border-b-2 px-3 py-2.5 font-medium",
                    active
                      ? "border-accent text-ink"
                      : "border-transparent text-muted hover:text-ink",
                  )
                : classNames(
                    "rounded-md px-3 py-1.5 font-medium",
                    active
                      ? "bg-surface text-ink shadow-card"
                      : "text-muted hover:text-ink",
                  ),
            )}
          >
            {item.label}
            {item.count !== undefined && (
              <span
                className={classNames(
                  "rounded-full px-1.5 py-0.5 font-mono text-[10px]",
                  active ? "bg-accent-soft text-accent" : "bg-surface text-faint",
                )}
              >
                {item.count}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}
