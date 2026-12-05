import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

interface SettingsCardProps {
  title: string;
  description: string;
  icon: LucideIcon;
  children: ReactNode;
  footer?: ReactNode;
}

/** Shared frame for every settings section. */
export function SettingsCard({ title, description, icon: Icon, children, footer }: SettingsCardProps) {
  return (
    <section className="surface">
      <div className="flex items-start gap-3 border-b border-line px-4 py-3.5">
        <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-surface text-muted">
          <Icon className="h-3.5 w-3.5" aria-hidden="true" />
        </span>
        <div>
          <h2 className="text-[14px] font-semibold text-ink">{title}</h2>
          <p className="mt-0.5 text-[12px] text-muted">{description}</p>
        </div>
      </div>
      <div className="px-4 py-3">{children}</div>
      {footer && <div className="border-t border-line bg-sidebar px-4 py-2.5">{footer}</div>}
    </section>
  );
}
