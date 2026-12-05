import { useState, type FormEvent } from "react";
import { z } from "zod";
import type { Memory, MemoryCategory, MemoryInput, MemoryStatus } from "../../types/memory";
import { MEMORY_CATEGORIES, MEMORY_SOURCES, MEMORY_STATUSES } from "../../types/memory";
import { formatPercent } from "../../utils/formatters";
import { Button } from "../common/Button";
import { Modal } from "../common/Modal";
import { Select } from "../common/Select";

const schema = z.object({
  subject: z.string().trim().min(2, "Subject must be at least 2 characters."),
  attribute: z.string().trim().min(2, "Attribute must be at least 2 characters."),
  value: z.string().trim().min(1, "Value is required.").max(240, "Keep the value under 240 characters."),
  category: z.enum([
    "Education",
    "Skills",
    "Work",
    "Projects",
    "Preferences",
    "Personal",
    "Goals",
    "Interests",
    "Technology",
    "Other",
  ]),
  status: z.enum(["current", "historical", "disputed", "archived"]),
  source: z.enum(MEMORY_SOURCES),
  confidence: z.coerce.number().min(0, "Confidence must be 0–1.").max(1, "Confidence must be 0–1."),
  context: z.string().max(400, "Context is limited to 400 characters."),
});

type FormState = {
  subject: string;
  attribute: string;
  value: string;
  category: MemoryCategory;
  status: MemoryStatus;
  source: string;
  confidence: string;
  context: string;
};

function initialState(memory?: Memory | null): FormState {
  return {
    subject: memory?.subject ?? "User",
    attribute: memory?.attribute ?? "",
    value: memory?.value ?? "",
    category: memory?.category ?? "Personal",
    status: memory?.status ?? "current",
    source: memory?.source ?? "Manual entry",
    confidence: String(memory?.confidence ?? 0.85),
    context: memory?.context ?? "",
  };
}

const FIELD_CLASS =
  "h-9 w-full rounded-md border border-line bg-surface px-3 text-[13px] text-ink placeholder:text-faint transition-colors hover:border-line-strong focus:border-line-strong focus:outline-none focus:ring-1 focus:ring-accent";

interface MemoryFormProps {
  open: boolean;
  memory?: Memory | null;
  onClose: () => void;
  onSubmit: (input: MemoryInput) => Promise<void>;
}

export function MemoryForm({ open, memory, onClose, onSubmit }: MemoryFormProps) {
  const [form, setForm] = useState<FormState>(() => initialState(memory));
  const [errors, setErrors] = useState<Partial<Record<keyof FormState, string>>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const update = <K extends keyof FormState>(key: K, value: FormState[K]) => {
    setForm((current) => ({ ...current, [key]: value }));
    setErrors((current) => ({ ...current, [key]: undefined }));
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setFormError(null);

    const parsed = schema.safeParse({ ...form, confidence: Number(form.confidence) });
    if (!parsed.success) {
      const fieldErrors: Partial<Record<keyof FormState, string>> = {};
      for (const issue of parsed.error.issues) {
        const key = issue.path[0] as keyof FormState;
        if (!fieldErrors[key]) fieldErrors[key] = issue.message;
      }
      setErrors(fieldErrors);
      return;
    }

    setIsSubmitting(true);
    try {
      await onSubmit({
        subject: parsed.data.subject,
        attribute: parsed.data.attribute,
        value: parsed.data.value,
        category: parsed.data.category,
        status: parsed.data.status,
        source: parsed.data.source,
        confidence: parsed.data.confidence,
        context: parsed.data.context,
      });
    } catch {
      setFormError("The memory could not be saved. Please try again.");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={memory ? "Edit memory" : "Add memory"}
      description={
        memory
          ? "Changes are recorded in the audit trail as a new version."
          : "Facts are stored as structured, time-versioned memories."
      }
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={isSubmitting}>
            Cancel
          </Button>
          <Button type="submit" form="memory-form" variant="primary" isLoading={isSubmitting}>
            {memory ? "Save changes" : "Create memory"}
          </Button>
        </>
      }
    >
      <form id="memory-form" onSubmit={handleSubmit} className="space-y-4" noValidate>
        {formError && (
          <p role="alert" className="rounded-md border border-danger-soft bg-danger-soft px-3 py-2 text-[12px] text-danger">
            {formError}
          </p>
        )}

        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label htmlFor="memory-subject" className="mb-1.5 block text-[11px] font-medium uppercase tracking-[0.08em] text-faint">
              Subject
            </label>
            <input
              id="memory-subject"
              value={form.subject}
              onChange={(event) => update("subject", event.target.value)}
              className={FIELD_CLASS}
              placeholder="User"
              aria-invalid={Boolean(errors.subject)}
            />
            {errors.subject && <p className="mt-1 text-[11px] text-danger">{errors.subject}</p>}
          </div>

          <div>
            <label htmlFor="memory-attribute" className="mb-1.5 block text-[11px] font-medium uppercase tracking-[0.08em] text-faint">
              Attribute
            </label>
            <input
              id="memory-attribute"
              value={form.attribute}
              onChange={(event) => update("attribute", event.target.value)}
              className={FIELD_CLASS}
              placeholder="Location"
              aria-invalid={Boolean(errors.attribute)}
            />
            {errors.attribute && <p className="mt-1 text-[11px] text-danger">{errors.attribute}</p>}
          </div>
        </div>

        <div>
          <label htmlFor="memory-value" className="mb-1.5 block text-[11px] font-medium uppercase tracking-[0.08em] text-faint">
            Value
          </label>
          <input
            id="memory-value"
            value={form.value}
            onChange={(event) => update("value", event.target.value)}
            className={FIELD_CLASS}
            placeholder="Berlin, Germany"
            aria-invalid={Boolean(errors.value)}
          />
          {errors.value && <p className="mt-1 text-[11px] text-danger">{errors.value}</p>}
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <Select
            label="Category"
            value={form.category}
            onChange={(value) => update("category", value as MemoryCategory)}
            options={MEMORY_CATEGORIES.map((category) => ({ value: category, label: category }))}
          />
          <Select
            label="Status"
            value={form.status}
            onChange={(value) => update("status", value as MemoryStatus)}
            options={MEMORY_STATUSES.map((status) => ({
              value: status,
              label: status.charAt(0).toUpperCase() + status.slice(1),
            }))}
          />
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <Select
            label="Source"
            value={form.source}
            onChange={(value) => update("source", value)}
            options={MEMORY_SOURCES.map((source) => ({ value: source, label: source }))}
          />
          <div>
            <div className="mb-1.5 flex items-center justify-between">
              <label htmlFor="memory-confidence" className="text-[11px] font-medium uppercase tracking-[0.08em] text-faint">
                Confidence
              </label>
              <span className="font-mono text-[11px] text-muted">{Number(form.confidence).toFixed(2)}</span>
            </div>
            <input
              id="memory-confidence"
              type="range"
              min={0}
              max={1}
              step={0.01}
              value={form.confidence}
              onChange={(event) => update("confidence", event.target.value)}
              className="h-9 w-full accent-[#8B9CFB]"
              aria-valuetext={formatPercent(Number(form.confidence))}
            />
            {errors.confidence && <p className="text-[11px] text-danger">{errors.confidence}</p>}
          </div>
        </div>

        <div>
          <label htmlFor="memory-context" className="mb-1.5 block text-[11px] font-medium uppercase tracking-[0.08em] text-faint">
            Context <span className="normal-case tracking-normal text-faint">(optional)</span>
          </label>
          <textarea
            id="memory-context"
            value={form.context}
            onChange={(event) => update("context", event.target.value)}
            rows={3}
            className="w-full resize-none rounded-md border border-line bg-surface px-3 py-2 text-[13px] leading-5 text-ink placeholder:text-faint transition-colors hover:border-line-strong focus:border-line-strong focus:outline-none focus:ring-1 focus:ring-accent"
            placeholder="Where this came from, or what it corrects."
            aria-invalid={Boolean(errors.context)}
          />
          {errors.context && <p className="mt-1 text-[11px] text-danger">{errors.context}</p>}
        </div>
      </form>
    </Modal>
  );
}
