import { Bot } from "lucide-react";

export function TypingIndicator({ label = "Extracting memories…" }: { label?: string }) {
  return (
    <div className="flex items-center gap-3" aria-live="polite">
      <div className="flex h-8 w-8 items-center justify-center rounded-full bg-accent-soft text-accent">
        <Bot className="h-4 w-4" aria-hidden="true" />
      </div>
      <div className="flex items-center gap-2 rounded-lg border border-line bg-card px-3.5 py-2.5">
        <span className="sr-only">MemoryMesh is typing</span>
        <span className="h-1.5 w-1.5 animate-blink rounded-full bg-muted" style={{ animationDelay: "0ms" }} />
        <span className="h-1.5 w-1.5 animate-blink rounded-full bg-muted" style={{ animationDelay: "160ms" }} />
        <span className="h-1.5 w-1.5 animate-blink rounded-full bg-muted" style={{ animationDelay: "320ms" }} />
        <span className="ml-1 text-[11px] text-faint">{label}</span>
      </div>
    </div>
  );
}
