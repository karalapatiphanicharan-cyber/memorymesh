import { Cpu, Database, GitCompare, Layers, Workflow } from "lucide-react";
import type { ExtractionResponse, ExtractionStatus } from "../../types/candidate";
import type { Message } from "../../types/message";
import { useDatabase } from "../../hooks/useDatabase";
import { getConflictStats } from "../../services/conflictService";

const PIPELINE = [
  "Split the message into explicit facts",
  "Ground each value in the source text",
  "Validate and categorize candidates",
  "Store candidates as pending review",
  "Approve or reject before a memory is written",
];

const RETRIEVAL_PIPELINE = [
  "Validate the question and embed it locally",
  "Find semantically similar stored memories",
  "Filter by category, status and temporal validity",
  "Rerank and build an evidence package",
  "Answer only from evidence, or refuse when none is found",
];

interface ChatSidebarProps {
  messages: Message[];
  status: ExtractionStatus | null;
  meta: ExtractionResponse | null;
  mode?: "ask" | "capture";
}

export function ChatSidebar({ messages, status, meta, mode = "capture" }: ChatSidebarProps) {
  const { db } = useDatabase();
  const conflictStats = getConflictStats(db.conflicts);
  const active = status?.active_provider ?? null;

  return (
    <div className="space-y-3">
      <div className="surface p-3.5">
        <h2 className="text-[12px] font-medium uppercase tracking-[0.08em] text-faint">
          Memory activity
        </h2>
        <dl className="mt-3 space-y-2.5">
          {[
            { label: "Memories stored", value: db.memories.length, icon: Database },
            {
              label: "Current facts",
              value: db.memories.filter((m) => m.status === "current").length,
              icon: Layers,
            },
            {
              label: "Open conflicts",
              value: conflictStats.pending + conflictStats.disputed,
              icon: GitCompare,
            },
            { label: "Messages this session", value: messages.length, icon: Workflow },
          ].map((item) => {
            const Icon = item.icon;
            return (
              <div key={item.label} className="flex items-center justify-between gap-2">
                <dt className="flex items-center gap-2 text-[12px] text-muted">
                  <Icon className="h-3.5 w-3.5 text-faint" aria-hidden="true" />
                  {item.label}
                </dt>
                <dd className="font-mono text-[12px] text-ink">{item.value}</dd>
              </div>
            );
          })}
        </dl>
      </div>

      {mode === "capture" && (
      <div className="surface p-3.5">
        <h2 className="flex items-center gap-1.5 text-[12px] font-medium uppercase tracking-[0.08em] text-faint">
          <Cpu className="h-3.5 w-3.5" aria-hidden="true" />
          Extraction engine
        </h2>
        <dl className="mt-2.5 space-y-2 text-[11px]">
          <div className="flex items-center justify-between gap-2">
            <dt className="text-faint">Active provider</dt>
            <dd className="font-mono text-ink">
              {active === "ollama" ? "Ollama" : active === "rules" ? "Rules" : "Checking…"}
            </dd>
          </div>
          <div className="flex items-center justify-between gap-2">
            <dt className="text-faint">Model</dt>
            <dd className="max-w-[60%] truncate font-mono text-muted">{status?.model ?? "—"}</dd>
          </div>
          <div className="flex items-center justify-between gap-2">
            <dt className="text-faint">Ollama</dt>
            <dd className={status?.ollama_available ? "text-success" : "text-warning"}>
              {status ? (status.ollama_available ? "reachable" : "unavailable") : "—"}
            </dd>
          </div>
          <div className="flex items-center justify-between gap-2">
            <dt className="text-faint">Fallback</dt>
            <dd className={status?.fallback_available ? "text-muted" : "text-danger"}>
              {status ? (status.fallback_available ? "available" : "disabled") : "—"}
            </dd>
          </div>
        </dl>
        <p className="mt-2.5 text-[10px] leading-4 text-faint">
          {status?.message ?? "Checking the configured extraction provider."}
        </p>
      </div>
      )}

      {mode === "capture" && (
      <div className="surface p-3.5">
        <h2 className="text-[12px] font-medium uppercase tracking-[0.08em] text-faint">
          Latest extraction
        </h2>
        {meta ? (
          <div className="mt-2 space-y-1.5">
            <p className="text-[12px] text-ink">
              {meta.candidate_count} {meta.candidate_count === 1 ? "candidate" : "candidates"} ·{" "}
              <span className="text-muted">
                {meta.extraction_method === "ollama" ? "local model" : "rule fallback"}
              </span>
            </p>
            <p className="text-[10px] leading-4 text-faint">
              {meta.insufficient
                ? "No supported facts were found in the last message."
                : "Review pending candidates in the conversation before they become memories."}
            </p>
          </div>
        ) : (
          <p className="mt-2 text-[11px] leading-5 text-faint">
            Send a message to see candidate facts here. Extraction never writes a memory on its
            own.
          </p>
        )}
      </div>
      )}

      <div className="surface p-3.5">
        <h2 className="flex items-center gap-1.5 text-[12px] font-medium uppercase tracking-[0.08em] text-faint">
          <Workflow className="h-3.5 w-3.5" aria-hidden="true" />
          {mode === "ask" ? "How an answer is built" : "How a turn is processed"}
        </h2>
        <ol className="mt-2.5 space-y-2">
          {(mode === "ask" ? RETRIEVAL_PIPELINE : PIPELINE).map((step, index) => (
            <li key={step} className="flex gap-2.5 text-[11px] leading-4 text-muted">
              <span className="flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-surface font-mono text-[9px] text-faint">
                {index + 1}
              </span>
              {step}
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}
