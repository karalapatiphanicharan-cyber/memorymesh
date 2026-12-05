import { Loader2, MessageSquare, Sparkles } from "lucide-react";
import { useEffect, useRef } from "react";
import type {
  ConversationMessage as ConversationMessageType,
  DecisionType,
  ProposalEdits,
} from "../../types/chat";
import { ChatInput } from "./ChatInput";
import { ConversationMessage } from "./ConversationMessage";
import { TypingIndicator } from "./TypingIndicator";

const SUGGESTIONS = [
  "Which university am I studying at?",
  "What are my skills?",
  "I recently started learning Rust.",
  "Forget my old project.",
];

interface ConversationWindowProps {
  title: string;
  messages: ConversationMessageType[];
  isLoading: boolean;
  isSending: boolean;
  error: string | null;
  busyProposalId: string | null;
  onSend: (text: string) => void;
  onApprove: (proposalId: string, decision?: DecisionType) => void;
  onReject: (proposalId: string) => void;
  onUpdateProposal: (proposalId: string, edits: ProposalEdits) => Promise<boolean>;
}

export function ConversationWindow({
  title,
  messages,
  isLoading,
  isSending,
  error,
  busyProposalId,
  onSend,
  onApprove,
  onReject,
  onUpdateProposal,
}: ConversationWindowProps) {
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const container = scrollRef.current;
    if (container) container.scrollTop = container.scrollHeight;
  }, [messages.length, isSending, busyProposalId]);

  return (
    <div className="surface flex h-[calc(100vh-190px)] min-h-[560px] flex-col overflow-hidden">
      <div className="flex items-center justify-between gap-3 border-b border-line px-4 py-3">
        <div className="min-w-0">
          <h2 className="truncate text-[13px] font-medium text-ink">{title}</h2>
          <p className="truncate text-[11px] text-faint">
            Answers cite stored memories · nothing is saved without approval
          </p>
        </div>
        <span className="hidden rounded-full border border-line bg-surface px-2 py-0.5 text-[10px] text-muted sm:block">
          Phase 8
        </span>
      </div>

      {error && (
        <p
          role="alert"
          className="border-b border-danger-soft bg-danger-soft px-4 py-2 text-[11px] text-danger"
        >
          {error}
        </p>
      )}

      <div ref={scrollRef} className="flex-1 space-y-5 overflow-y-auto px-4 py-5">
        {isLoading && messages.length === 0 ? (
          <div className="flex h-full items-center justify-center gap-2 text-[12px] text-muted">
            <Loader2 className="h-4 w-4 animate-spin text-accent" aria-hidden="true" />
            Loading conversation…
          </div>
        ) : messages.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center text-center">
            <div className="flex h-11 w-11 items-center justify-center rounded-full border border-line bg-surface text-accent">
              <MessageSquare className="h-5 w-5" aria-hidden="true" />
            </div>
            <h3 className="mt-3 text-sm font-medium text-ink">Ask your memories</h3>
            <p className="mt-1 max-w-md text-[12px] leading-5 text-muted">
              Ask a question and the answer is built only from stored memories that
              pass semantic retrieval. Share a new fact and MemoryMesh proposes it for
              your approval instead of saving it automatically.
            </p>
            <div className="mt-4 flex max-w-lg flex-wrap justify-center gap-2">
              {SUGGESTIONS.map((suggestion) => (
                <button
                  key={suggestion}
                  type="button"
                  onClick={() => onSend(suggestion)}
                  disabled={isSending}
                  className="rounded-full border border-line bg-surface px-3 py-1.5 text-[11px] text-muted transition-colors hover:border-line-strong hover:text-ink disabled:opacity-50"
                >
                  {suggestion}
                </button>
              ))}
            </div>
            <p className="mt-4 flex items-center gap-1.5 text-[10px] text-faint">
              <Sparkles className="h-3 w-3" aria-hidden="true" />
              Conversation context is separate from long-term memory.
            </p>
          </div>
        ) : (
          messages.map((message) => (
            <ConversationMessage
              key={message.message_id}
              message={message}
              busyProposalId={busyProposalId}
              onApprove={onApprove}
              onReject={onReject}
              onUpdateProposal={onUpdateProposal}
            />
          ))
        )}

        {isSending && <TypingIndicator label="Thinking through your memories…" />}
      </div>

      <ChatInput
        onSend={onSend}
        disabled={isSending || isLoading}
        placeholder="Ask about your memories, or share something new…"
      />
    </div>
  );
}
