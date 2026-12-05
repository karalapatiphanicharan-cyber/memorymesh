import { Archive, Check, Loader2, MessageSquare, Pencil, Plus, Trash2, X } from "lucide-react";
import { useState } from "react";
import type { ConversationSummary } from "../../types/chat";
import { formatRelative } from "../../utils/dateUtils";
import { classNames } from "../../utils/formatters";
import { Button } from "../common/Button";
import { ConfirmDialog } from "../common/ConfirmDialog";

interface ConversationSidebarProps {
  conversations: ConversationSummary[];
  activeId: string | null;
  isLoading: boolean;
  onCreate: () => void;
  onSelect: (conversationId: string) => void;
  onRename: (conversationId: string, title: string) => Promise<boolean>;
  onArchive: (conversationId: string) => Promise<boolean>;
  onDelete: (conversationId: string) => Promise<boolean>;
}

export function ConversationSidebar({
  conversations,
  activeId,
  isLoading,
  onCreate,
  onSelect,
  onRename,
  onArchive,
  onDelete,
}: ConversationSidebarProps) {
  const [editingId, setEditingId] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [busyId, setBusyId] = useState<string | null>(null);
  const [pendingDelete, setPendingDelete] = useState<ConversationSummary | null>(null);

  const startRename = (conversation: ConversationSummary) => {
    setEditingId(conversation.conversation_id);
    setDraft(conversation.title);
  };

  const commitRename = async (conversationId: string) => {
    const title = draft.trim();
    if (!title) {
      setEditingId(null);
      return;
    }
    setBusyId(conversationId);
    await onRename(conversationId, title);
    setBusyId(null);
    setEditingId(null);
  };

  const archive = async (conversationId: string) => {
    setBusyId(conversationId);
    await onArchive(conversationId);
    setBusyId(null);
  };

  return (
    <aside className="surface flex h-[calc(100vh-190px)] min-h-[420px] flex-col overflow-hidden">
      <div className="border-b border-line px-3 py-3">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-[11px] font-medium uppercase tracking-[0.08em] text-faint">
            Conversations
          </h2>
          {isLoading && <Loader2 className="h-3.5 w-3.5 animate-spin text-faint" aria-hidden="true" />}
        </div>
        <Button
          variant="secondary"
          size="sm"
          fullWidth
          className="mt-2"
          icon={<Plus className="h-3.5 w-3.5" />}
          onClick={onCreate}
        >
          New conversation
        </Button>
      </div>

      <div className="flex-1 overflow-y-auto p-2">
        {conversations.length === 0 && !isLoading ? (
          <p className="px-2 py-6 text-center text-[11px] leading-5 text-faint">
            No conversations yet. Start one to ask about your memories.
          </p>
        ) : (
          <ul className="space-y-1">
            {conversations.map((conversation) => {
              const active = conversation.conversation_id === activeId;
              const busy = busyId === conversation.conversation_id;
              return (
                <li key={conversation.conversation_id}>
                  <div
                    className={classNames(
                      "group rounded-md border px-2.5 py-2 transition-colors",
                      active
                        ? "border-line-strong bg-raised"
                        : "border-transparent hover:border-line hover:bg-surface",
                    )}
                  >
                    {editingId === conversation.conversation_id ? (
                      <div className="flex items-center gap-1">
                        <input
                          value={draft}
                          onChange={(event) => setDraft(event.target.value)}
                          onKeyDown={(event) => {
                            if (event.key === "Enter") {
                              event.preventDefault();
                              void commitRename(conversation.conversation_id);
                            }
                            if (event.key === "Escape") setEditingId(null);
                          }}
                          autoFocus
                          aria-label="Conversation title"
                          className="h-7 min-w-0 flex-1 rounded border border-line bg-card px-1.5 text-[12px] text-ink focus:outline-none focus:ring-1 focus:ring-accent"
                        />
                        <button
                          type="button"
                          onClick={() => void commitRename(conversation.conversation_id)}
                          className="rounded p-1 text-success hover:bg-surface"
                          aria-label="Save title"
                        >
                          <Check className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => setEditingId(null)}
                          className="rounded p-1 text-faint hover:bg-surface"
                          aria-label="Cancel rename"
                        >
                          <X className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    ) : (
                      <>
                        <button
                          type="button"
                          onClick={() => onSelect(conversation.conversation_id)}
                          className="block w-full text-left"
                        >
                          <span className="flex items-center gap-1.5">
                            <MessageSquare className="h-3 w-3 shrink-0 text-faint" aria-hidden="true" />
                            <span className="truncate text-[12px] font-medium text-ink">
                              {conversation.title}
                            </span>
                          </span>
                          <span className="mt-0.5 block truncate text-[10px] text-faint">
                            {conversation.last_message_preview || "Empty conversation"}
                          </span>
                          <span className="mt-0.5 block font-mono text-[9px] text-faint">
                            {conversation.message_count} messages ·{" "}
                            {formatRelative(conversation.updated_at)}
                          </span>
                        </button>
                        <div className="mt-1 flex items-center justify-end gap-0.5 opacity-0 transition-opacity group-hover:opacity-100 focus-within:opacity-100">
                          <button
                            type="button"
                            onClick={() => startRename(conversation)}
                            className="rounded p-1 text-faint hover:bg-card hover:text-ink"
                            aria-label={`Rename ${conversation.title}`}
                            title="Rename"
                          >
                            <Pencil className="h-3 w-3" />
                          </button>
                          <button
                            type="button"
                            onClick={() => void archive(conversation.conversation_id)}
                            disabled={busy}
                            className="rounded p-1 text-faint hover:bg-card hover:text-ink disabled:opacity-40"
                            aria-label={`Archive ${conversation.title}`}
                            title="Archive (keeps memories)"
                          >
                            <Archive className="h-3 w-3" />
                          </button>
                          <button
                            type="button"
                            onClick={() => setPendingDelete(conversation)}
                            disabled={busy}
                            className="rounded p-1 text-faint hover:bg-danger-soft hover:text-danger disabled:opacity-40"
                            aria-label={`Delete ${conversation.title}`}
                            title="Delete conversation"
                          >
                            <Trash2 className="h-3 w-3" />
                          </button>
                        </div>
                      </>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      <p className="border-t border-line px-3 py-2 text-[10px] leading-4 text-faint">
        Deleting a conversation never deletes a stored memory.
      </p>

      <ConfirmDialog
        open={pendingDelete !== null}
        title="Delete this conversation?"
        description="The conversation and its messages will be removed. Stored long-term memories, their history and audit records are not affected."
        confirmLabel="Delete conversation"
        onConfirm={async () => {
          const conversation = pendingDelete;
          setPendingDelete(null);
          if (conversation) {
            setBusyId(conversation.conversation_id);
            await onDelete(conversation.conversation_id);
            setBusyId(null);
          }
        }}
        onCancel={() => setPendingDelete(null)}
      />
    </aside>
  );
}
