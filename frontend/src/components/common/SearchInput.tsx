import { Search, X } from "lucide-react";
import type { ChangeEvent } from "react";
import { classNames } from "../../utils/formatters";

interface SearchInputProps {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  label?: string;
  className?: string;
  inputClassName?: string;
  size?: "sm" | "md";
  shortcut?: string;
}

export function SearchInput({
  value,
  onChange,
  placeholder = "Search…",
  label = "Search",
  className,
  inputClassName,
  size = "md",
  shortcut,
}: SearchInputProps) {
  const handleChange = (event: ChangeEvent<HTMLInputElement>) => onChange(event.target.value);

  return (
    <div className={classNames("relative flex items-center", className)}>
      <Search
        className="pointer-events-none absolute left-3 h-4 w-4 text-faint"
        aria-hidden="true"
      />
      <input
        type="search"
        value={value}
        onChange={handleChange}
        placeholder={placeholder}
        aria-label={label}
        className={classNames(
          "w-full rounded-md border border-line bg-surface pl-9 pr-16 text-[13px] text-ink placeholder:text-faint",
          "transition-colors hover:border-line-strong focus:border-line-strong focus:outline-none focus:ring-1 focus:ring-accent",
          "[&::-webkit-search-cancel-button]:hidden",
          size === "sm" ? "h-8" : "h-9",
          inputClassName,
        )}
      />
      <div className="absolute right-2 flex items-center gap-1">
        {value ? (
          <button
            type="button"
            onClick={() => onChange("")}
            aria-label="Clear search"
            className="flex h-6 w-6 items-center justify-center rounded text-faint hover:bg-raised hover:text-ink"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        ) : (
          shortcut && (
            <kbd className="hidden rounded border border-line bg-card px-1.5 py-0.5 font-mono text-[10px] text-faint sm:block">
              {shortcut}
            </kbd>
          )
        )}
      </div>
    </div>
  );
}
