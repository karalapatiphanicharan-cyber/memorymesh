import { ArrowDownRight, ArrowUpRight, type LucideIcon } from "lucide-react";
import { classNames } from "../../utils/formatters";

interface StatCardProps {
  label: string;
  value: string | number;
  description: string;
  icon: LucideIcon;
  trend?: number;
  accent?: "accent" | "success" | "warning" | "info";
}

const ACCENTS: Record<NonNullable<StatCardProps["accent"]>, string> = {
  accent: "bg-accent-soft text-accent",
  success: "bg-success-soft text-success",
  warning: "bg-warning-soft text-warning",
  info: "bg-info-soft text-info",
};

export function StatCard({ label, value, description, icon: Icon, trend, accent = "accent" }: StatCardProps) {
  const positive = (trend ?? 0) >= 0;

  return (
    <div className="surface flex flex-col gap-3 p-4">
      <div className="flex items-start justify-between gap-3">
        <span className="text-[11px] font-medium uppercase tracking-[0.08em] text-faint">{label}</span>
        <span className={classNames("flex h-8 w-8 items-center justify-center rounded-md", ACCENTS[accent])}>
          <Icon className="h-4 w-4" aria-hidden="true" />
        </span>
      </div>
      <div className="flex items-end gap-2.5">
        <span className="font-mono text-[26px] font-medium leading-none tracking-[-0.02em] text-ink">
          {value}
        </span>
        {trend !== undefined && (
          <span
            className={classNames(
              "mb-0.5 inline-flex items-center gap-0.5 text-[11px] font-medium",
              positive ? "text-success" : "text-danger",
            )}
          >
            {positive ? (
              <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
            ) : (
              <ArrowDownRight className="h-3 w-3" aria-hidden="true" />
            )}
            {Math.abs(trend)}%
          </span>
        )}
      </div>
      <p className="text-[12px] leading-4 text-muted">{description}</p>
    </div>
  );
}
