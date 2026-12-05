import type { ReactNode } from "react";
import { classNames } from "../../utils/formatters";

interface PageContainerProps {
  children: ReactNode;
  className?: string;
  width?: "default" | "wide" | "full";
}

export function PageContainer({ children, className, width = "default" }: PageContainerProps) {
  return (
    <div
      className={classNames(
        "mx-auto w-full px-4 py-5 sm:px-6 sm:py-6",
        width === "default" && "max-w-[1440px]",
        width === "wide" && "max-w-[1680px]",
        width === "full" && "max-w-none",
        className,
      )}
    >
      {children}
    </div>
  );
}
