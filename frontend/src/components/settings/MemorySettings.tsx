import { Brain, SlidersHorizontal } from "lucide-react";
import { useSystemStatus } from "../../hooks/useSystemStatus";
import { MEMORY_CATEGORIES } from "../../types/memory";
import { Badge } from "../common/Badge";
import { SettingsCard } from "./SettingsCard";

/**
 * Read-only operational information. Per-request retrieval settings are
 * environment configuration, not browser preferences, so no fake controls are
 * shown here.
 */
export function MemorySettings() {
  const { status } = useSystemStatus();

  return (
    <div className="space-y-3">
      <SettingsCard
        title="Supported categories"
        description="Memory categories accepted by the API and stored in MongoDB."
        icon={SlidersHorizontal}
        footer={
          <p className="text-[11px] text-faint">
            Categories are fixed by the backend schema; filtering happens in Memory Explorer.
          </p>
        }
      >
        <div className="flex flex-wrap gap-1.5">
          {MEMORY_CATEGORIES.map((category) => (
            <span
              key={category}
              className="rounded-full border border-line bg-surface px-2.5 py-1 text-[11px] text-muted"
            >
              {category}
            </span>
          ))}
        </div>
      </SettingsCard>

      <SettingsCard
        title="Retrieval and embeddings"
        description="Actual state of the local semantic stack."
        icon={Brain}
        footer={
          <p className="text-[11px] leading-4 text-faint">
            Similarity thresholds and result counts are configured with backend environment
            variables. They are read-only here so the browser cannot weaken retrieval policy.
          </p>
        }
      >
        <dl className="divide-y divide-line">
          <div className="flex items-center justify-between gap-4 py-2">
            <dt className="text-[12px] text-faint">Embedding model</dt>
            <dd className="max-w-[60%] truncate font-mono text-[12px] text-ink">
              {status?.embeddings.model_name ?? "—"}
            </dd>
          </div>
          <div className="flex items-center justify-between gap-4 py-2">
            <dt className="text-[12px] text-faint">Model state</dt>
            <dd>
              <Badge tone={status?.embeddings.available ? "success" : "warning"} dot>
                {status?.embeddings.status ?? "checking…"}
              </Badge>
            </dd>
          </div>
          <div className="flex items-center justify-between gap-4 py-2">
            <dt className="text-[12px] text-faint">Device / dimensions</dt>
            <dd className="font-mono text-[12px] text-muted">
              {status ? `${status.embeddings.device} · ${status.embeddings.dimension ?? "lazy"}` : "—"}
            </dd>
          </div>
          <div className="flex items-center justify-between gap-4 py-2">
            <dt className="text-[12px] text-faint">Semantic search</dt>
            <dd>
              <Badge tone={status?.capabilities.semantic_search ? "success" : "warning"} dot>
                {status?.capabilities.semantic_search ? "Available" : "Unavailable"}
              </Badge>
            </dd>
          </div>
        </dl>
      </SettingsCard>

      <SettingsCard
        title="Extraction model"
        description="Read-only view of the configured extraction provider."
        icon={Brain}
        footer={
          <p className="text-[11px] leading-4 text-faint">
            Extraction never writes a memory; candidates wait for review. When Ollama is
            unavailable, deterministic rules remain active.
          </p>
        }
      >
        <dl className="divide-y divide-line">
          <div className="flex items-center justify-between gap-4 py-2">
            <dt className="text-[12px] text-faint">Configured provider</dt>
            <dd className="font-mono text-[12px] text-ink">
              {status?.llm.configured_provider ?? "checking…"}
            </dd>
          </div>
          <div className="flex items-center justify-between gap-4 py-2">
            <dt className="text-[12px] text-faint">Active extractor</dt>
            <dd className="text-[12px] text-muted">
              {status
                ? status.llm.available
                  ? "Local model (Ollama)"
                  : "Deterministic rule fallback"
                : "checking…"}
            </dd>
          </div>
          <div className="flex items-center justify-between gap-4 py-2">
            <dt className="text-[12px] text-faint">Ollama model</dt>
            <dd className="max-w-[60%] truncate font-mono text-[12px] text-ink">
              {status?.llm.model ?? "—"}
            </dd>
          </div>
          <div className="flex items-center justify-between gap-4 py-2">
            <dt className="text-[12px] text-faint">Ollama reachable</dt>
            <dd className="text-[12px] text-muted">
              {status ? (status.llm.available ? "yes" : "no") : "checking…"}
            </dd>
          </div>
          <div className="flex items-center justify-between gap-4 py-2">
            <dt className="text-[12px] text-faint">Rule fallback</dt>
            <dd>
              <Badge tone={status?.llm.fallback_available ? "success" : "danger"} dot>
                {status?.llm.fallback_available ? "Available" : "Disabled"}
              </Badge>
            </dd>
          </div>
        </dl>
      </SettingsCard>
    </div>
  );
}
