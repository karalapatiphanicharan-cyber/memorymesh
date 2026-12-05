import { useState } from "react";
import type { MemoryProposal, ProposalEdits } from "../../types/chat";
import { MEMORY_CATEGORIES, type MemoryCategory } from "../../types/memory";
import { Button } from "../common/Button";

const INPUT =
  "h-8 w-full rounded border border-line bg-surface px-2 text-[12px] text-ink placeholder:text-faint focus:border-line-strong focus:outline-none focus:ring-1 focus:ring-accent";

interface MemoryProposalEditorProps {
  proposal: MemoryProposal;
  busy: boolean;
  onSave: (edits: ProposalEdits) => void;
  onCancel: () => void;
}

/** Edits before approval; saving re-runs the Phase 5 analysis on the server. */
export function MemoryProposalEditor({
  proposal,
  busy,
  onSave,
  onCancel,
}: MemoryProposalEditorProps) {
  const proposed = proposal.proposed;
  const [subject, setSubject] = useState(proposed?.subject ?? "");
  const [attribute, setAttribute] = useState(proposed?.attribute ?? "");
  const [value, setValue] = useState(proposed?.value ?? "");
  const [category, setCategory] = useState<MemoryCategory>(
    proposed?.category ?? "Other",
  );
  const [context, setContext] = useState(proposed?.context ?? "");

  if (!proposed) return null;

  const dirty =
    subject !== proposed.subject ||
    attribute !== proposed.attribute ||
    value !== proposed.value ||
    category !== proposed.category ||
    context !== proposed.context;

  return (
    <div className="mt-2 space-y-2 rounded-md border border-line bg-sidebar p-2.5">
      <div className="grid gap-2 sm:grid-cols-2">
        <label className="block">
          <span className="mb-1 block text-[10px] uppercase tracking-[0.08em] text-faint">Subject</span>
          <input
            value={subject}
            onChange={(event) => setSubject(event.target.value)}
            className={INPUT}
            disabled={busy}
            aria-label="Proposal subject"
          />
        </label>
        <label className="block">
          <span className="mb-1 block text-[10px] uppercase tracking-[0.08em] text-faint">Attribute</span>
          <input
            value={attribute}
            onChange={(event) => setAttribute(event.target.value)}
            className={INPUT}
            disabled={busy}
            aria-label="Proposal attribute"
          />
        </label>
      </div>
      <label className="block">
        <span className="mb-1 block text-[10px] uppercase tracking-[0.08em] text-faint">Value</span>
        <input
          value={value}
          onChange={(event) => setValue(event.target.value)}
          className={INPUT}
          disabled={busy}
          aria-label="Proposal value"
        />
      </label>
      <div className="grid gap-2 sm:grid-cols-2">
        <label className="block">
          <span className="mb-1 block text-[10px] uppercase tracking-[0.08em] text-faint">Category</span>
          <select
            value={category}
            onChange={(event) => setCategory(event.target.value as MemoryCategory)}
            className={INPUT}
            disabled={busy}
            aria-label="Proposal category"
          >
            {MEMORY_CATEGORIES.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </label>
        <label className="block">
          <span className="mb-1 block text-[10px] uppercase tracking-[0.08em] text-faint">Context</span>
          <input
            value={context}
            onChange={(event) => setContext(event.target.value)}
            className={INPUT}
            disabled={busy}
            aria-label="Proposal context"
          />
        </label>
      </div>
      <div className="flex flex-wrap items-center justify-end gap-1.5">
        <Button variant="ghost" size="sm" onClick={onCancel} disabled={busy}>
          Cancel
        </Button>
        <Button
          variant="primary"
          size="sm"
          isLoading={busy}
          disabled={busy || !subject.trim() || !attribute.trim() || !value.trim() || !dirty}
          onClick={() =>
            onSave({
              subject: subject.trim(),
              attribute: attribute.trim(),
              value: value.trim(),
              category,
              context: context.trim(),
            })
          }
        >
          Save & re-check conflicts
        </Button>
      </div>
    </div>
  );
}
