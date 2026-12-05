import type { ButtonHTMLAttributes, ReactNode } from "react";
import { classNames } from "../../utils/formatters";

interface IconButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  label: string;
  icon: ReactNode;
  variant?: "ghost" | "secondary";
  size?: "sm" | "md";
}

export function IconButton({
  label,
  icon,
  variant = "ghost",
  size = "md",
  className,
  type = "button",
  ...props
}: IconButtonProps) {
  return (
    <button
      type={type}
      aria-label={label}
      title={label}
      className={classNames(
        "inline-flex items-center justify-center rounded-md border transition-colors duration-150",
        "disabled:cursor-not-allowed disabled:opacity-45",
        size === "sm" ? "h-7 w-7" : "h-9 w-9",
        variant === "ghost"
          ? "border-transparent bg-transparent text-muted hover:bg-surface hover:text-ink"
          : "border-line bg-surface text-muted hover:border-line-strong hover:text-ink",
        className,
      )}
      {...props}
    >
      {icon}
    </button>
  );
}
