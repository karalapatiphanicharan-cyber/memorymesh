import type { ReactNode } from "react";
import { classNames } from "../../utils/formatters";

type BadgeTone = "neutral" | "accent" | "success" | "warning" | "danger" | "info" | "violet";

const TONES: Record<BadgeTone, string> = {
  neutral: "border-line bg-surface text-muted",
  accent: "border-transparent bg-accent-soft text-accent",
  success: "border-success-soft bg-success-soft text-success",
  warning: "border-warning-soft bg-warning-soft text-warning",
  danger: "border-danger-soft bg-danger-soft text-danger",
  info: "border-info-soft bg-info-soft text-info",
  violet: "border-[#A78BFA]/25 bg-violet-soft text-violet",
};

interface BadgeProps {
  children: ReactNode;
  tone?: BadgeTone;
  dot?: boolean;
  className?: string;
  mono?: boolean;
}

export function Badge({ children, tone = "neutral", dot = false, className, mono }: BadgeProps) {
  return (
    <span
      className={classNames(
        "inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[11px] font-medium leading-5",
        TONES[tone],
        mono && "font-mono uppercase tracking-[0.04em]",
        className,
      )}
    >
      {dot && <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden="true" />}
      {children}
    </span>
  );
}
