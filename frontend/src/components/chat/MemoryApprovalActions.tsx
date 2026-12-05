import { Check, Loader2, Pencil, X } from "lucide-react";
import { useState } from "react";
import type { DecisionType, MemoryProposal } from "../../types/chat";
import { Button } from "../common/Button";

const DECISIONS: DecisionType[] = ["REPLACE", "MODIFY", "COEXIST", "REJECT"];

interface MemoryApprovalActionsProps {
  proposal: MemoryProposal;
  busy: boolean;
  decision: DecisionType | "";
  onDecisionChange: (decision: DecisionType) => void;
  onApprove: (decision?: DecisionType) => void;
  onReject: () => void;
  onEdit: () => void;
}

/**
 * Approval is the only action that writes. The label never claims success
 * before the backend response arrives.
 */
export function MemoryApprovalActions({
  proposal,
  busy,
  decision,
  onDecisionChange,
  onApprove,
  onReject,
  onEdit,
}: MemoryApprovalActionsProps) {
  const [confirmReject, setConfirmReject] = useState(false);
  const isDelete = proposal.kind === "delete";
  const isUpdate = proposal.kind === "update";
  const approveLabel = isDelete
    ? "Confirm delete"
    : isUpdate
      ? "Approve change"
      : "Approve & save";

  return (
    <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 border-t border-line pt-2.5">
      <div className="flex flex-wrap items-center gap-1.5">
        {confirmReject ? (
          <>
            <span className="text-[11px] text-muted">Reject this proposal?</span>
            <Button variant="secondary" size="sm" onClick={() => setConfirmReject(false)} disabled={busy}>
              Cancel
            </Button>
            <Button variant="danger" size="sm" onClick={onReject} disabled={busy}>
              Confirm reject
            </Button>
          </>
        ) : (
          <>
            <Button
              variant="ghost"
              size="sm"
              icon={<X className="h-3.5 w-3.5" />}
              onClick={() => setConfirmReject(true)}
              disabled={busy}
            >
              Reject
            </Button>
            {!isDelete && (
              <Button variant="ghost" size="sm" icon={<Pencil className="h-3.5 w-3.5" />} onClick={onEdit} disabled={busy}>
                Edit
              </Button>
            )}
          </>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-1.5">
        {isUpdate && (
          <select
            value={decision}
            onChange={(event) => onDecisionChange(event.target.value as DecisionType)}
            disabled={busy}
            aria-label="Resolution decision"
            className="h-8 rounded border border-line bg-card px-2 text-[11px] text-ink"
          >
            <option value="">Use proposed decision</option>
            {DECISIONS.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        )}
        <Button
          variant={isDelete ? "danger" : "primary"}
          size="sm"
          disabled={busy}
          isLoading={busy}
          icon={
            busy ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Check className="h-3.5 w-3.5" />
            )
          }
          onClick={() => onApprove(decision || undefined)}
        >
          {busy ? "Applying…" : approveLabel}
        </Button>
      </div>
    </div>
  );
}
