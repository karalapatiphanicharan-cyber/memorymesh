import { ChevronDown } from "lucide-react";
import { useId } from "react";
import { classNames } from "../../utils/formatters";

export interface SelectOption {
  value: string;
  label: string;
}

interface SelectProps {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: SelectOption[];
  hideLabel?: boolean;
  className?: string;
  size?: "sm" | "md";
}

export function Select({
  label,
  value,
  onChange,
  options,
  hideLabel = false,
  className,
  size = "md",
}: SelectProps) {
  const id = useId();

  return (
    <div className={classNames("flex flex-col gap-1.5", className)}>
      <label
        htmlFor={id}
        className={classNames(
          "text-[11px] font-medium uppercase tracking-[0.08em] text-faint",
          hideLabel && "sr-only",
        )}
      >
        {label}
      </label>
      <div className="relative">
        <select
          id={id}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          className={classNames(
            "w-full appearance-none rounded-md border border-line bg-surface pl-3 pr-8 text-[13px] text-ink",
            "transition-colors hover:border-line-strong focus:border-line-strong focus:outline-none focus:ring-1 focus:ring-accent",
            size === "sm" ? "h-8" : "h-9",
          )}
        >
          {options.map((option) => (
            <option key={option.value} value={option.value} className="bg-card text-ink">
              {option.label}
            </option>
          ))}
        </select>
        <ChevronDown
          className="pointer-events-none absolute right-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-faint"
          aria-hidden="true"
        />
      </div>
    </div>
  );
}
