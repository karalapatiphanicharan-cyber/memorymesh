import { Check, CheckCheck, ShieldQuestion, XCircle } from "lucide-react";
import type { ConflictDecision, MemoryConflict } from "../../types/conflict";
import { Button } from "../common/Button";

interface ConflictResolutionPanelProps {
  conflict: MemoryConflict;
  isBusy: boolean;
  onResolve: (decision: ConflictDecision) => void;
}

const ACTIONS: Array<{
  decision: ConflictDecision;
  label: string;
  description: string;
  variant: "primary" | "secondary" | "danger";
  icon: React.ReactNode;
}> = [
  {
    decision: "REPLACE",
    label: "Accept update",
    description: "Incoming becomes current; the previous value closes and is kept as history.",
    variant: "primary",
    icon: <Check className="h-3.5 w-3.5" />,
  },
  {
    decision: "COEXIST",
    label: "Keep both",
    description: "Both values stay valid and are disambiguated by scope or time.",
    variant: "secondary",
    icon: <CheckCheck className="h-3.5 w-3.5" />,
  },
  {
    decision: "DISPUTE",
    label: "Mark disputed",
    description: "Leave the conflict open. Neither value is treated as settled fact.",
    variant: "secondary",
    icon: <ShieldQuestion className="h-3.5 w-3.5" />,
  },
  {
    decision: "REJECT",
    label: "Reject new information",
    description: "Incoming is archived for audit and excluded from retrieval.",
    variant: "danger",
    icon: <XCircle className="h-3.5 w-3.5" />,
  },
];

export function ConflictResolutionPanel({ conflict, isBusy, onResolve }: ConflictResolutionPanelProps) {
  const isHandled = conflict.status === "resolved" || conflict.status === "rejected";

  return (
    <div className="surface p-4">
      <h2 className="text-[14px] font-semibold text-ink">Resolve this conflict</h2>
      <p className="mt-0.5 text-[12px] text-muted">
        Actions are applied by the backend. The previous value is kept in history and
        the affected memories, graph and timeline are refreshed after it confirms.
      </p>

      {isHandled && (
        <p className="mt-3 rounded-md border border-line bg-surface px-3 py-2 text-[12px] leading-5 text-muted">
          This conflict was already handled
          {conflict.resolution ? ` with ${conflict.resolution}` : ""}. Reopening decisions is not
          available in this preview phase.
        </p>
      )}

      <div className="mt-3 grid gap-2 sm:grid-cols-2">
        {ACTIONS.map((action) => (
          <Button
            key={action.decision}
            variant={action.variant}
            size="md"
            disabled={isHandled || isBusy}
            icon={action.icon}
            onClick={() => onResolve(action.decision)}
            className="justify-start"
          >
            {action.label}
          </Button>
        ))}
      </div>

      <dl className="mt-3 grid gap-2 sm:grid-cols-2">
        {ACTIONS.map((action) => (
          <div key={`${action.decision}-help`} className="rounded border border-line bg-surface px-2.5 py-2">
            <dt className="font-mono text-[10px] uppercase tracking-[0.06em] text-faint">
              {action.decision}
            </dt>
            <dd className="mt-0.5 text-[11px] leading-4 text-muted">{action.description}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
