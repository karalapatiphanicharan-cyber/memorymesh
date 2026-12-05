import { useId } from "react";
import { classNames } from "../../utils/formatters";

interface ToggleProps {
  checked: boolean;
  onChange: (checked: boolean) => void;
  label: string;
  description?: string;
  disabled?: boolean;
}

/** Accessible switch used across the settings sections. */
export function Toggle({ checked, onChange, label, description, disabled = false }: ToggleProps) {
  const id = useId();

  return (
    <div className="flex items-start justify-between gap-4 py-2.5">
      <div className="min-w-0">
        <label
          htmlFor={id}
          className={classNames("block text-[13px] text-ink", disabled && "text-muted")}
        >
          {label}
        </label>
        {description && <p className="mt-0.5 text-[11px] leading-4 text-faint">{description}</p>}
      </div>
      <button
        id={id}
        type="button"
        role="switch"
        aria-checked={checked}
        aria-label={label}
        disabled={disabled}
        onClick={() => onChange(!checked)}
        className={classNames(
          "relative mt-0.5 h-5 w-9 shrink-0 rounded-full border transition-colors",
          "disabled:cursor-not-allowed disabled:opacity-45",
          checked ? "border-transparent bg-accent" : "border-line bg-surface",
        )}
      >
        <span
          className={classNames(
            "absolute top-0.5 h-3.5 w-3.5 rounded-full transition-[left] duration-150",
            checked ? "left-[18px] bg-[#0B0D10]" : "left-0.5 bg-muted",
          )}
          aria-hidden="true"
        />
      </button>
    </div>
  );
}
