import { X } from "lucide-react";
import { useEffect } from "react";
import { NavLink } from "react-router-dom";
import { classNames } from "../../utils/formatters";
import { IconButton } from "../common/IconButton";
import { NAV_SECTIONS } from "./Sidebar";

interface MobileNavigationProps {
  open: boolean;
  onClose: () => void;
}

export function MobileNavigation({ open, onClose }: MobileNavigationProps) {
  useEffect(() => {
    if (!open) return;
    const handleKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    document.addEventListener("keydown", handleKey);
    return () => {
      document.body.style.overflow = previousOverflow;
      document.removeEventListener("keydown", handleKey);
    };
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-40 lg:hidden">
      <div className="absolute inset-0 animate-fade-in bg-black/70" onClick={onClose} aria-hidden="true" />
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Navigation"
        className="absolute inset-y-0 left-0 flex w-[280px] animate-slide-in-right flex-col border-r border-line-strong bg-sidebar"
      >
        <div className="flex h-[60px] shrink-0 items-center justify-between border-b border-line px-4">
          <div className="flex items-center gap-2.5">
            <img src="/logo.svg" alt="" className="h-8 w-8" />
            <span>
              <span className="block text-[14px] font-semibold leading-4 text-ink">MemoryMesh</span>
              <span className="block text-[11px] leading-4 text-faint">Intelligent Memory System</span>
            </span>
          </div>
          <IconButton label="Close navigation" size="sm" onClick={onClose} icon={<X className="h-4 w-4" />} />
        </div>

        <nav className="flex-1 overflow-y-auto px-2.5 py-4" aria-label="Primary mobile">
          {NAV_SECTIONS.map((section) => (
            <div key={section.title} className="mb-5 last:mb-0">
              <p className="mb-1.5 px-2 text-[10px] font-medium uppercase tracking-[0.1em] text-faint">
                {section.title}
              </p>
              <ul className="space-y-0.5">
                {section.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <li key={item.to}>
                      <NavLink
                        to={item.to}
                        onClick={onClose}
                        className={({ isActive }) =>
                          classNames(
                            "relative flex h-10 items-center gap-2.5 rounded-md px-2 text-[13px] transition-colors",
                            isActive
                              ? "bg-accent-soft font-medium text-ink"
                              : "text-muted hover:bg-surface hover:text-ink",
                          )
                        }
                      >
                        {({ isActive }) => (
                          <>
                            {isActive && (
                              <span className="absolute left-0 top-1/2 h-4 w-[2px] -translate-y-1/2 rounded-full bg-accent" aria-hidden="true" />
                            )}
                            <Icon
                              className={classNames("h-4 w-4", isActive ? "text-accent" : "text-faint")}
                              aria-hidden="true"
                            />
                            {item.label}
                          </>
                        )}
                      </NavLink>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </nav>
      </div>
    </div>
  );
}
