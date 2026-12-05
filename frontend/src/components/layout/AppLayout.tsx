import { useEffect, useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { useDatabase } from "../../hooks/useDatabase";
import { classNames } from "../../utils/formatters";
import { ErrorBoundary } from "../common/ErrorBoundary";
import { Header } from "./Header";
import { MobileNavigation } from "./MobileNavigation";
import { Sidebar } from "./Sidebar";
import { SystemStatusBanner } from "./SystemStatusBanner";

const TITLES: Record<string, string> = {
  "/dashboard": "Dashboard",
  "/chat": "AI Memory Assistant",
  "/memories": "Memory Explorer",
  "/graph": "Memory Graph",
  "/timeline": "Memory Timeline",
  "/conflicts": "Memory Conflicts",
  "/settings": "Settings",
};

export function AppLayout() {
  const location = useLocation();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const { error, reload } = useDatabase();

  useEffect(() => {
    setMobileOpen(false);
    const label = TITLES[location.pathname];
    document.title = label ? `${label} · MemoryMesh` : "MemoryMesh — Intelligent Memory System";
  }, [location.pathname]);

  return (
    <div className="min-h-screen bg-canvas">
      <Sidebar collapsed={collapsed} onToggle={() => setCollapsed((value) => !value)} />
      <MobileNavigation open={mobileOpen} onClose={() => setMobileOpen(false)} />

      <div
        className={classNames(
          "flex min-h-screen flex-col transition-[padding] duration-200",
          collapsed ? "lg:pl-[72px]" : "lg:pl-[248px]",
        )}
      >
        <Header onOpenMobileNav={() => setMobileOpen(true)} />
        <main id="main-content" className="flex-1">
          {error && (
            <div className="flex flex-wrap items-center gap-2 border-b border-danger/40 bg-danger-soft px-4 py-2 text-[12px] text-danger sm:px-6">
              <span>{error}</span>
              <button
                type="button"
                className="underline underline-offset-2 hover:text-ink"
                onClick={() => void reload()}
              >
                Retry
              </button>
            </div>
          )}
          <SystemStatusBanner />
          <ErrorBoundary>
            <Outlet />
          </ErrorBoundary>
        </main>
        <footer className="border-t border-line px-4 py-4 sm:px-6">
          <p className="text-[11px] text-faint">
            MemoryMesh Phase 8 · Production hardening, cited memory answers and reviewed memory changes
          </p>
        </footer>
      </div>
    </div>
  );
}
