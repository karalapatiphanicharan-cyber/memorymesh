import { Info, ServerCog, UserRound } from "lucide-react";
import { useDatabase } from "../../hooks/useDatabase";
import { useSystemStatus } from "../../hooks/useSystemStatus";
import { Badge } from "../common/Badge";
import { SettingsCard } from "./SettingsCard";

export function GeneralSettings() {
  const { db } = useDatabase();
  const { status } = useSystemStatus();

  const rows = [
    { label: "Product", value: "MemoryMesh" },
    { label: "Version", value: status ? `${status.api.version} · Phase 8` : "0.8.0 · Phase 8" },
    { label: "Environment", value: status?.api.environment ?? "local development" },
    { label: "Data source", value: "FastAPI · MongoDB" },
    { label: "Active mode", value: status ? status.mode : "checking…" },
  ];

  return (
    <div className="space-y-3">
      <SettingsCard
        title="Application information"
        description="What this build contains and where its data comes from."
        icon={Info}
        footer={
          <p className="text-[11px] text-faint">
            {db.memories.length} memories · {db.conflicts.length} conflicts · {db.events.length} audit events loaded from the API.
          </p>
        }
      >
        <dl className="divide-y divide-line">
          {rows.map((row) => (
            <div key={row.label} className="flex items-center justify-between gap-4 py-2">
              <dt className="text-[12px] text-faint">{row.label}</dt>
              <dd className="text-right text-[12px] text-ink">
                {row.label === "Active mode" ? (
                  <Badge
                    tone={
                      status?.mode === "full"
                        ? "success"
                        : status?.mode === "degraded"
                          ? "warning"
                          : status?.mode === "offline"
                            ? "danger"
                            : "neutral"
                    }
                    dot
                  >
                    {row.value}
                  </Badge>
                ) : (
                  row.value
                )}
              </dd>
            </div>
          ))}
          <div className="flex items-center justify-between gap-4 py-2">
            <dt className="text-[12px] text-faint">API connection</dt>
            <dd>
              <Badge tone={db.error ? "danger" : db.isLoaded ? "success" : "warning"} dot>
                {db.error ? "Unavailable" : db.isLoaded ? "Connected" : "Connecting…"}
              </Badge>
            </dd>
          </div>
        </dl>
      </SettingsCard>

      <SettingsCard
        title="Workspace"
        description="This build is a single demonstration workspace."
        icon={UserRound}
        footer={
          <p className="text-[11px] leading-4 text-faint">
            Authentication and per-user isolation are not implemented. Every visitor shares this
            workspace; do not store sensitive personal data on a public deployment.
          </p>
        }
      >
        <dl className="divide-y divide-line">
          <div className="flex items-center justify-between gap-4 py-2">
            <dt className="text-[12px] text-faint">Workspace</dt>
            <dd className="text-[12px] text-ink">MemoryMesh Demo</dd>
          </div>
          <div className="flex items-center justify-between gap-4 py-2">
            <dt className="text-[12px] text-faint">Owner</dt>
            <dd className="text-[12px] text-ink">Alex Morgan (demo profile)</dd>
          </div>
          <div className="flex items-center justify-between gap-4 py-2">
            <dt className="text-[12px] text-faint">Stored conversations</dt>
            <dd className="font-mono text-[12px] text-ink">
              {status?.database.counts.conversations ?? "—"}
            </dd>
          </div>
        </dl>
      </SettingsCard>

      <SettingsCard
        title="AI provider status"
        description="Capabilities reported by the running backend."
        icon={ServerCog}
      >
        <dl className="divide-y divide-line">
          <div className="flex items-center justify-between gap-4 py-2">
            <dt className="text-[12px] text-faint">Semantic retrieval</dt>
            <dd>
              <Badge tone={status?.capabilities.semantic_search ? "success" : "warning"} dot>
                {status?.capabilities.semantic_search ? "Available" : "Unavailable"}
              </Badge>
            </dd>
          </div>
          <div className="flex items-center justify-between gap-4 py-2">
            <dt className="text-[12px] text-faint">Local LLM</dt>
            <dd>
              <Badge tone={status?.llm.available ? "success" : "neutral"} dot>
                {status?.llm.available ? "Available" : "Not available"}
              </Badge>
            </dd>
          </div>
          <div className="flex items-center justify-between gap-4 py-2">
            <dt className="text-[12px] text-faint">Extraction fallback</dt>
            <dd className="text-[12px] text-muted">
              {status?.llm.fallback_available ? "Deterministic rules" : "Disabled"}
            </dd>
          </div>
        </dl>
      </SettingsCard>
    </div>
  );
}
