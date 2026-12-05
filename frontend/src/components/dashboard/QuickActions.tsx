import { GitCompare, MessageSquare, Plus, Share2 } from "lucide-react";
import { useNavigate } from "react-router-dom";

const ACTIONS = [
  {
    label: "Add memory",
    description: "Store a fact manually",
    icon: Plus,
    to: "/memories?new=1",
  },
  {
    label: "Open AI chat",
    description: "Add memories conversationally",
    icon: MessageSquare,
    to: "/chat",
  },
  {
    label: "Explore graph",
    description: "See how facts connect",
    icon: Share2,
    to: "/graph",
  },
  {
    label: "View conflicts",
    description: "Review contradictions",
    icon: GitCompare,
    to: "/conflicts",
  },
];

export function QuickActions() {
  const navigate = useNavigate();

  return (
    <div className="surface p-4">
      <h2 className="text-[14px] font-semibold text-ink">Quick actions</h2>
      <p className="mt-0.5 text-[12px] text-muted">Common entry points for the workspace.</p>

      <div className="mt-3 grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
        {ACTIONS.map((action) => {
          const Icon = action.icon;
          return (
            <button
              key={action.label}
              type="button"
              onClick={() => navigate(action.to)}
              className="group flex items-center gap-3 rounded-md border border-line bg-surface px-3 py-2.5 text-left transition-colors hover:border-line-strong hover:bg-raised"
            >
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-accent-soft text-accent">
                <Icon className="h-4 w-4" aria-hidden="true" />
              </span>
              <span className="min-w-0">
                <span className="block truncate text-[12px] font-medium text-ink">{action.label}</span>
                <span className="block truncate text-[11px] text-faint">{action.description}</span>
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
