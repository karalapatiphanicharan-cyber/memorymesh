import { AlertTriangle, Archive, Check, CopyX, ExternalLink, Loader2, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import type { DecisionType, MemoryProposal, ProposalEdits } from "../../types/chat";
import { Badge } from "../common/Badge";
import { ConfirmDialog } from "../common/ConfirmDialog";
import { ConflictWarning } from "./ConflictWarning";
import { MemoryApprovalActions } from "./MemoryApprovalActions";
import { MemoryChangePreview } from "./MemoryChangePreview";
import { MemoryProposalEditor } from "./MemoryProposalEditor";

interface MemoryProposalCardProps {
  proposal: MemoryProposal;
  busy: boolean;
  onApprove: (proposalId: string, decision?: DecisionType) => void;
  onReject: (proposalId: string) => void;
  onUpdate: (proposalId: string, edits: ProposalEdits) => Promise<boolean>;
}

const KIND_LABEL: Record<string, string> = {
  add: "New memory",
  update: "Memory change",
  delete: "Memory deletion",
};

const STATUS_TONE: Record<string, "warning" | "danger" | "success" | "neutral"> = {
  pending: "warning",
  duplicate: "neutral",
  approved: "success",
  rejected: "neutral",
};

export function MemoryProposalCard({
  proposal,
  busy,
  onApprove,
  onReject,
  onUpdate,
}: MemoryProposalCardProps) {
  const [editing, setEditing] = useState(false);
  const [decision, setDecision] = useState<DecisionType | "">("");
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [saving, setSaving] = useState(false);

  const resolved = proposal.status === "approved" || proposal.status === "rejected";
  const isDelete = proposal.kind === "delete";

  const handleSave = async (edits: ProposalEdits) => {
    setSaving(true);
    const ok = await onUpdate(proposal.proposal_id, edits);
    setSaving(false);
    if (ok) setEditing(false);
  };

  return (
    <li className="rounded-md border border-line bg-card p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex min-w-0 items-center gap-2">
          {isDelete ? (
            <Archive className="h-3.5 w-3.5 text-danger" aria-hidden="true" />
          ) : (
            <ShieldCheck className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
          )}
          <span className="text-[11px] font-medium text-ink">
            {KIND_LABEL[proposal.kind] ?? "Memory proposal"}
          </span>
          <span className="truncate font-mono text-[10px] text-faint">
            {proposal.proposal_id}
          </span>
        </div>
        <div className="flex items-center gap-1.5">
          {proposal.decision && !isDelete && (
            <Badge tone="violet">{proposal.decision}</Badge>
          )}
          <Badge tone={STATUS_TONE[proposal.status] ?? "neutral"}>
            {proposal.status === "duplicate" ? "already stored" : proposal.status}
          </Badge>
        </div>
      </div>

      <div className="mt-2">
        <MemoryChangePreview proposal={proposal} />
      </div>

      {proposal.status === "duplicate" && (
        <div className="mt-2 flex items-start gap-1.5 rounded border border-line bg-surface px-2.5 py-2">
          <CopyX className="mt-0.5 h-3.5 w-3.5 shrink-0 text-faint" aria-hidden="true" />
          <p className="text-[11px] leading-5 text-muted">
            {proposal.message ||
              "This information already appears to be stored, so no new record will be created."}
          </p>
        </div>
      )}

      {!isDelete && <ConflictWarning proposal={proposal} />}

      {proposal.related.length > 0 && proposal.kind === "add" && (
        <div className="mt-2">
          <p className="text-[10px] uppercase tracking-[0.08em] text-faint">
            Related stored memories
          </p>
          <ul className="mt-1 space-y-1">
            {proposal.related.slice(0, 3).map((memory) => (
              <li key={memory.memory_id} className="flex items-center justify-between gap-2 rounded border border-line bg-surface px-2 py-1">
                <span className="truncate text-[11px] text-muted">
                  {memory.attribute}: {memory.value}
                </span>
                <Link
                  to={`/memories?memory=${encodeURIComponent(memory.memory_id)}`}
                  className="inline-flex shrink-0 items-center gap-1 text-[10px] text-accent hover:underline"
                >
                  view <ExternalLink className="h-3 w-3" aria-hidden="true" />
                </Link>
              </li>
            ))}
          </ul>
        </div>
      )}

      {editing && !resolved && (
        <MemoryProposalEditor
          proposal={proposal}
          busy={saving}
          onSave={handleSave}
          onCancel={() => setEditing(false)}
        />
      )}

      {resolved && (
        <p
          className={
            proposal.status === "approved"
              ? "mt-2 flex items-start gap-1.5 text-[11px] leading-5 text-success"
              : "mt-2 flex items-start gap-1.5 text-[11px] leading-5 text-faint"
          }
        >
          <Check className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>
            {proposal.message ||
              (proposal.status === "approved"
                ? "Applied. The change is recorded with history and provenance."
                : "Rejected. No memory was created or changed.")}
            {proposal.status === "approved" && proposal.memory_id && (
              <>
                {" "}
                <Link
                  to={`/memories?memory=${encodeURIComponent(proposal.memory_id)}`}
                  className="text-accent hover:underline"
                >
                  Open memory
                </Link>
              </>
            )}
          </span>
        </p>
      )}

      {proposal.status === "pending" && (
        <>
          <MemoryApprovalActions
            proposal={proposal}
            busy={busy || saving}
            decision={decision}
            onDecisionChange={setDecision}
            onApprove={(chosen) => {
              if (isDelete) {
                setConfirmDelete(true);
                return;
              }
              onApprove(proposal.proposal_id, chosen);
            }}
            onReject={() => onReject(proposal.proposal_id)}
            onEdit={() => setEditing((current) => !current)}
          />
          <p className="mt-1.5 flex items-start gap-1.5 text-[10px] leading-4 text-faint">
            <AlertTriangle className="mt-px h-3 w-3 shrink-0" aria-hidden="true" />
            {isDelete
              ? "Deletion archives the memory. Nothing is removed until you confirm."
              : "Nothing is stored or changed until you approve."}
          </p>
        </>
      )}

      {busy && proposal.status === "pending" && (
        <span className="sr-only" aria-live="polite">
          <Loader2 className="h-3 w-3 animate-spin" /> Applying the proposal
        </span>
      )}

      <ConfirmDialog
        open={confirmDelete}
        title="Delete this memory?"
        description={
          proposal.target_memory
            ? `“${proposal.target_memory.attribute}: ${proposal.target_memory.value}” will be archived. History and audit records are retained and the memory is excluded from retrieval.`
            : "This memory will be archived. History is retained."
        }
        confirmLabel="Delete memory"
        isLoading={busy}
        onConfirm={() => {
          setConfirmDelete(false);
          onApprove(proposal.proposal_id);
        }}
        onCancel={() => setConfirmDelete(false)}
      />
    </li>
  );
}
