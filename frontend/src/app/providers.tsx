import type { ReactNode } from "react";
import { ToastProvider } from "../components/common/Toast";

/**
 * The workspace uses a small external store plus hooks; only toast
 * notifications need a shared provider.
 */
export function AppProviders({ children }: { children: ReactNode }) {
  return <ToastProvider>{children}</ToastProvider>;
}
