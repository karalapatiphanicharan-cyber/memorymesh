import { PageHeader } from "../components/common/PageHeader";
import { PageContainer } from "../components/layout/PageContainer";
import { DataSettings } from "../components/settings/DataSettings";
import { DisplaySettings } from "../components/settings/DisplaySettings";
import { GeneralSettings } from "../components/settings/GeneralSettings";
import { MemorySettings } from "../components/settings/MemorySettings";
import { Tabs } from "../components/common/Tabs";
import { useState } from "react";

const TABS = [
  { id: "general", label: "General" },
  { id: "memory", label: "Memory preferences" },
  { id: "display", label: "Display" },
  { id: "data", label: "Data management" },
];

export function SettingsPage() {
  const [tab, setTab] = useState("general");

  return (
    <PageContainer>
      <PageHeader
        title="Settings"
        description="Inspect the active configuration, AI capabilities and data controls."
        eyebrow={
          <span className="inline-flex items-center gap-1.5 rounded-full border border-line bg-card px-2.5 py-1 text-[11px] text-muted">
            <span className="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden="true" />
            Read-only configuration · live status
          </span>
        }
      />

      <div className="mt-4">
        <Tabs ariaLabel="Settings sections" items={TABS} value={tab} onChange={setTab} />
      </div>

      <div className="mt-4 max-w-3xl">
        {tab === "general" && <GeneralSettings />}
        {tab === "memory" && <MemorySettings />}
        {tab === "display" && <DisplaySettings />}
        {tab === "data" && <DataSettings />}
      </div>
    </PageContainer>
  );
}
