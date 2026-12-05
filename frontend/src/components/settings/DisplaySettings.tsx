import { Keyboard, Monitor, Moon } from "lucide-react";
import { SettingsCard } from "./SettingsCard";

const SHORTCUTS = [
  { keys: "⌘K / Ctrl K", action: "Focus global memory search" },
  { keys: "Enter", action: "Send a chat message" },
  { keys: "Shift + Enter", action: "Insert a new line in chat" },
  { keys: "Esc", action: "Close a dialog, drawer or menu" },
];

/** Informational display settings: no non-functional controls are exposed. */
export function DisplaySettings() {
  return (
    <div className="space-y-3">
      <SettingsCard
        title="Appearance"
        description="The interface is designed dark-first."
        icon={Moon}
      >
        <div className="flex items-center justify-between gap-4 py-2">
          <div>
            <p className="text-[13px] text-ink">Dark theme</p>
            <p className="mt-0.5 text-[11px] leading-4 text-faint">
              The only supported theme in this build. It is not user-configurable.
            </p>
          </div>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-line bg-surface px-2.5 py-1 text-[11px] text-muted">
            <span className="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden="true" />
            Active
          </span>
        </div>
      </SettingsCard>

      <SettingsCard
        title="Navigation"
        description="How the workspace shell behaves."
        icon={Monitor}
      >
        <p className="text-[12px] leading-5 text-muted">
          Use the sidebar toggle to collapse the desktop navigation to an icon rail. On smaller
          screens the menu button in the header opens the mobile navigation. Both controls are
          available on every page.
        </p>
      </SettingsCard>

      <SettingsCard
        title="Keyboard shortcuts"
        description="Faster access to the controls you use most."
        icon={Keyboard}
      >
        <dl className="divide-y divide-line">
          {SHORTCUTS.map((item) => (
            <div key={item.keys} className="flex items-center justify-between gap-4 py-2">
              <dt className="text-[12px] text-muted">{item.action}</dt>
              <dd className="rounded border border-line bg-surface px-2 py-0.5 font-mono text-[11px] text-ink">
                {item.keys}
              </dd>
            </div>
          ))}
        </dl>
      </SettingsCard>
    </div>
  );
}
