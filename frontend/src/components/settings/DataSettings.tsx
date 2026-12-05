import { Download, MessageSquare, ShieldCheck, Trash2 } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useDatabase } from "../../hooks/useDatabase";
import { Button } from "../common/Button";
import { useToast } from "../common/Toast";
import { SettingsCard } from "./SettingsCard";

function DataRow({
  title,
  description,
  icon,
  action,
}: {
  title: string;
  description: string;
  icon: React.ReactNode;
  action: React.ReactNode;
}) {
  return (
    <div className="flex flex-col gap-2 py-3 first:pt-0 last:pb-0 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex items-start gap-2.5">
        <span className="mt-0.5 text-faint" aria-hidden="true">
          {icon}
        </span>
        <div>
          <p className="text-[13px] text-ink">{title}</p>
          <p className="mt-0.5 text-[11px] leading-4 text-faint">{description}</p>
        </div>
      </div>
      {action}
    </div>
  );
}

export function DataSettings() {
  const { db } = useDatabase();
  const { notify } = useToast();
  const navigate = useNavigate();
  const [isExporting, setIsExporting] = useState(false);

  const handleExport = () => {
    setIsExporting(true);
    try {
      const payload = {
        product: "MemoryMesh",
        version: "0.8.0",
        exported_at: new Date().toISOString(),
        counts: {
          memories: db.memories.length,
          relations: db.relations.length,
          conflicts: db.conflicts.length,
          events: db.events.length,
        },
        memories: db.memories,
        relations: db.relations,
        conflicts: db.conflicts,
        events: db.events,
      };
      const blob = new Blob([JSON.stringify(payload, null, 2)], {
        type: "application/json",
      });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `memorymesh-export-${new Date().toISOString().slice(0, 10)}.json`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      notify({
        tone: "success",
        title: "Workspace exported",
        description: `${db.memories.length} memories and their relations were downloaded as JSON.`,
      });
    } catch {
      notify({
        tone: "error",
        title: "Export failed",
        description: "The browser could not create the download. Please try again.",
      });
    } finally {
      setIsExporting(false);
    }
  };

  return (
    <SettingsCard
      title="Data management"
      description="Export your workspace or navigate to the controls that remove records."
      icon={Download}
      footer={
        <p className="flex items-start gap-1.5 text-[11px] leading-4 text-faint">
          <ShieldCheck className="mt-px h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          Records live in MongoDB. There is no bulk-delete endpoint: memories are archived one at a
          time, and conversations are deleted from the chat sidebar. Use MongoDB Atlas backups for
          full-database snapshots.
        </p>
      }
    >
      <div className="divide-y divide-line">
        <DataRow
          title="Export workspace snapshot"
          description={`Download ${db.memories.length} loaded memories with relations, conflicts and audit events as JSON.`}
          icon={<Download className="h-4 w-4" />}
          action={
            <Button
              variant="secondary"
              size="sm"
              onClick={handleExport}
              isLoading={isExporting}
              disabled={!db.isLoaded}
            >
              Export JSON
            </Button>
          }
        />
        <DataRow
          title="Archive a memory"
          description="Open Memory Explorer, select a memory and archive it. Its history is retained."
          icon={<Trash2 className="h-4 w-4" />}
          action={
            <Button variant="secondary" size="sm" onClick={() => navigate("/memories")}>
              Open explorer
            </Button>
          }
        />
        <DataRow
          title="Delete a conversation"
          description="Open the AI assistant and delete conversations from the sidebar. Stored memories are not affected."
          icon={<MessageSquare className="h-4 w-4" />}
          action={
            <Button variant="secondary" size="sm" onClick={() => navigate("/chat")}>
              Open chat
            </Button>
          }
        />
      </div>
    </SettingsCard>
  );
}
