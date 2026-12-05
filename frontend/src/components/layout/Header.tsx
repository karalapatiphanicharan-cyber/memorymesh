import { Bell, ChevronDown, Menu, Search, Settings } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useDatabase } from "../../hooks/useDatabase";
import { formatRelative } from "../../utils/dateUtils";
import { classNames, initials } from "../../utils/formatters";
import { Dropdown } from "../common/Dropdown";
import { IconButton } from "../common/IconButton";
import { Breadcrumbs, type Crumb } from "./Breadcrumbs";

const PAGE_TITLES: Record<string, string> = {
  "/dashboard": "Dashboard",
  "/chat": "AI Memory Assistant",
  "/memories": "Memory Explorer",
  "/graph": "Memory Graph",
  "/timeline": "Memory Timeline",
  "/conflicts": "Memory Conflicts",
  "/settings": "Settings",
};

interface HeaderProps {
  onOpenMobileNav: () => void;
}

export function Header({ onOpenMobileNav }: HeaderProps) {
  const location = useLocation();
  const navigate = useNavigate();
  const { db } = useDatabase();
  const searchRef = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState("");

  const pageTitle = PAGE_TITLES[location.pathname] ?? "MemoryMesh";
  const recentEvents = [...db.events]
    .sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime())
    .slice(0, 3);

  useEffect(() => {
    const handleShortcut = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        searchRef.current?.focus();
      }
    };
    document.addEventListener("keydown", handleShortcut);
    return () => document.removeEventListener("keydown", handleShortcut);
  }, []);

  const crumbs: Crumb[] = [{ label: "Workspace", to: "/dashboard" }, { label: pageTitle }];

  const submitSearch = (event: React.FormEvent) => {
    event.preventDefault();
    const trimmed = query.trim();
    navigate(trimmed ? `/memories?q=${encodeURIComponent(trimmed)}` : "/memories");
  };

  return (
    <header className="sticky top-0 z-20 flex h-[60px] shrink-0 items-center gap-3 border-b border-line bg-canvas px-4 sm:px-6">
      <IconButton
        label="Open navigation"
        onClick={onOpenMobileNav}
        icon={<Menu className="h-5 w-5" />}
        className="lg:hidden"
      />

      <div className="hidden min-w-0 lg:block">
        <p className="truncate text-[13px] font-medium text-ink">{pageTitle}</p>
        <Breadcrumbs items={crumbs} />
      </div>

      <div className="flex flex-1 items-center justify-end gap-2 sm:gap-3">
        <form onSubmit={submitSearch} role="search" className="relative w-full max-w-[320px]">
          <Search
            className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-faint"
            aria-hidden="true"
          />
          <input
            ref={searchRef}
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search memories…"
            aria-label="Global memory search"
            className="h-9 w-full rounded-md border border-line bg-surface pl-9 pr-14 text-[13px] text-ink placeholder:text-faint transition-colors hover:border-line-strong focus:border-line-strong focus:outline-none focus:ring-1 focus:ring-accent [&::-webkit-search-cancel-button]:hidden"
          />
          <kbd className="pointer-events-none absolute right-2.5 top-1/2 hidden -translate-y-1/2 rounded border border-line bg-card px-1.5 py-0.5 font-mono text-[10px] text-faint sm:block">
            ⌘K
          </kbd>
        </form>

        <Dropdown
          label="Notifications"
          items={[
            ...recentEvents.map((event) => ({
              label: `${event.event_type.replace(/_/g, " ").toLowerCase()} · ${formatRelative(event.timestamp)}`,
              onSelect: () => navigate("/timeline"),
            })),
            { label: "View full timeline", onSelect: () => navigate("/timeline") },
          ]}
          trigger={({ toggle }) => (
            <button
              type="button"
              onClick={toggle}
              aria-label="Notifications"
              className="relative flex h-9 w-9 items-center justify-center rounded-md border border-line bg-surface text-muted transition-colors hover:border-line-strong hover:text-ink"
            >
              <Bell className="h-4 w-4" />
              {recentEvents.length > 0 && (
                <span
                  className="absolute right-2 top-2 h-1.5 w-1.5 rounded-full bg-warning ring-2 ring-canvas"
                  aria-hidden="true"
                />
              )}
            </button>
          )}
        />

        <div className="hidden h-6 w-px bg-line sm:block" aria-hidden="true" />

        <Dropdown
          label="Account"
          items={[
            { label: "Workspace settings", icon: <Settings className="h-3.5 w-3.5" />, onSelect: () => navigate("/settings") },
            { label: "Demo workspace · no sign-in", onSelect: () => navigate("/settings"), disabled: true },
          ]}
          trigger={({ toggle, open }) => (
            <button
              type="button"
              onClick={toggle}
              aria-label="Account menu"
              aria-expanded={open}
              className="flex items-center gap-2 rounded-md p-0.5 pr-1 transition-colors hover:bg-surface"
            >
              <span className="flex h-8 w-8 items-center justify-center rounded-full border border-line bg-raised text-[11px] font-medium text-ink">
                {initials("Alex Morgan")}
              </span>
              <span className="hidden text-left sm:block">
                <span className="block text-[12px] font-medium leading-4 text-ink">Alex Morgan</span>
                <span className="block text-[10px] leading-3 text-faint">Demo workspace</span>
              </span>
              <ChevronDown
                className={classNames("hidden h-3.5 w-3.5 text-faint transition-transform sm:block", open && "rotate-180")}
                aria-hidden="true"
              />
            </button>
          )}
        />
      </div>
    </header>
  );
}
