import {
  ChevronLeft,
  ChevronRight,
  GitCompare,
  History,
  LayoutDashboard,
  Layers,
  MessageSquare,
  Settings,
  Share2,
  type LucideIcon,
} from "lucide-react";
import { NavLink } from "react-router-dom";
import { useDatabase } from "../../hooks/useDatabase";
import { classNames } from "../../utils/formatters";
import { Tooltip } from "../common/Tooltip";

export interface NavItem {
  label: string;
  to: string;
  icon: LucideIcon;
}

export interface NavSection {
  title: string;
  items: NavItem[];
}

export const NAV_SECTIONS: NavSection[] = [
  {
    title: "Overview",
    items: [{ label: "Dashboard", to: "/dashboard", icon: LayoutDashboard }],
  },
  {
    title: "Memory",
    items: [
      { label: "AI Memory Chat", to: "/chat", icon: MessageSquare },
      { label: "Memory Explorer", to: "/memories", icon: Layers },
      { label: "Memory Graph", to: "/graph", icon: Share2 },
      { label: "Timeline", to: "/timeline", icon: History },
      { label: "Conflicts", to: "/conflicts", icon: GitCompare },
    ],
  },
  {
    title: "Preferences",
    items: [{ label: "Settings", to: "/settings", icon: Settings }],
  },
];

interface SidebarProps {
  collapsed: boolean;
  onToggle: () => void;
}

export function Sidebar({ collapsed, onToggle }: SidebarProps) {
  const { db } = useDatabase();
  const pendingConflicts = db.conflicts.filter((conflict) => conflict.status === "pending").length;

  return (
    <aside
      className={classNames(
        "fixed inset-y-0 left-0 z-30 hidden flex-col border-r border-line bg-sidebar transition-[width] duration-200 lg:flex",
        collapsed ? "w-[72px]" : "w-[248px]",
      )}
    >
      <div className={classNames("flex h-[60px] shrink-0 items-center border-b border-line", collapsed ? "justify-center px-2" : "justify-between px-4")}>
        <NavLink to="/dashboard" className="flex items-center gap-2.5" aria-label="MemoryMesh dashboard">
          <img src="/logo.svg" alt="" className="h-8 w-8 shrink-0" />
          {!collapsed && (
            <span className="min-w-0">
              <span className="block text-[14px] font-semibold leading-4 tracking-[-0.01em] text-ink">
                MemoryMesh
              </span>
              <span className="block text-[11px] leading-4 text-faint">Intelligent Memory System</span>
            </span>
          )}
        </NavLink>
        {!collapsed && (
          <button
            type="button"
            onClick={onToggle}
            aria-label="Collapse sidebar"
            className="flex h-7 w-7 items-center justify-center rounded-md text-faint transition-colors hover:bg-surface hover:text-ink"
          >
            <ChevronLeft className="h-4 w-4" />
          </button>
        )}
      </div>

      <nav className="flex-1 overflow-y-auto px-2.5 py-4 no-scrollbar" aria-label="Primary">
        {NAV_SECTIONS.map((section) => (
          <div key={section.title} className="mb-5 last:mb-0">
            {!collapsed ? (
              <p className="mb-1.5 px-2 text-[10px] font-medium uppercase tracking-[0.1em] text-faint">
                {section.title}
              </p>
            ) : (
              <div className="mx-auto mb-2 h-px w-6 bg-line" aria-hidden="true" />
            )}

            <ul className="space-y-0.5">
              {section.items.map((item) => {
                const Icon = item.icon;
                const showCount = item.to === "/conflicts" && pendingConflicts > 0;

                const link = (
                  <NavLink
                    to={item.to}
                    className={({ isActive }) =>
                      classNames(
                        "group relative flex items-center rounded-md text-[13px] transition-colors duration-150",
                        collapsed ? "h-9 w-full justify-center" : "h-9 gap-2.5 px-2",
                        isActive
                          ? "bg-accent-soft font-medium text-ink"
                          : "text-muted hover:bg-surface hover:text-ink",
                      )
                    }
                  >
                    {({ isActive }) => (
                      <>
                        {isActive && (
                          <span
                            className="absolute left-0 top-1/2 h-4 w-[2px] -translate-y-1/2 rounded-full bg-accent"
                            aria-hidden="true"
                          />
                        )}
                        <Icon
                          className={classNames("h-[16px] w-[16px] shrink-0", isActive ? "text-accent" : "text-faint group-hover:text-muted")}
                          aria-hidden="true"
                        />
                        {!collapsed && <span className="truncate">{item.label}</span>}
                        {!collapsed && showCount && (
                          <span className="ml-auto rounded-full bg-warning-soft px-1.5 py-0.5 font-mono text-[10px] text-warning">
                            {pendingConflicts}
                          </span>
                        )}
                        {collapsed && showCount && (
                          <span className="absolute right-1.5 top-1.5 h-1.5 w-1.5 rounded-full bg-warning" aria-hidden="true" />
                        )}
                      </>
                    )}
                  </NavLink>
                );

                return (
                  <li key={item.to}>
                    {collapsed ? (
                      <Tooltip content={item.label}>{link}</Tooltip>
                    ) : (
                      link
                    )}
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>

      <div className="shrink-0 border-t border-line p-2.5">
        {collapsed ? (
          <div className="flex justify-center">
            <button
              type="button"
              onClick={onToggle}
              aria-label="Expand sidebar"
              className="flex h-9 w-9 items-center justify-center rounded-md text-faint transition-colors hover:bg-surface hover:text-ink"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        ) : (
          <div className="rounded-md border border-line bg-card p-2.5">
            <p className="text-[11px] font-medium text-muted">Demo workspace</p>
            <p className="mt-0.5 text-[11px] leading-4 text-faint">
              FastAPI · MongoDB
            </p>
          </div>
        )}
      </div>
    </aside>
  );
}
