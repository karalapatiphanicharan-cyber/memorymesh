import { Bot, User } from "lucide-react";
import type {
  ConversationMessage as ConversationMessageType,
  DecisionType,
  ProposalEdits,
} from "../../types/chat";
import { formatTime } from "../../utils/dateUtils";
import { classNames } from "../../utils/formatters";
import { MemoryCitationList } from "./MemoryCitationList";
import { MemoryProposalCard } from "./MemoryProposalCard";

const INTENT_LABEL: Record<string, string> = {
  ASK_MEMORY: "memory answer",
  ADD_MEMORY: "new memory",
  UPDATE_MEMORY: "memory change",
  DELETE_MEMORY: "memory deletion",
  GENERAL_CONVERSATION: "conversation",
  CLARIFICATION: "clarification",
  UNKNOWN: "clarification",
};

interface ConversationMessageProps {
  message: ConversationMessageType;
  busyProposalId: string | null;
  onApprove: (proposalId: string, decision?: DecisionType) => void;
  onReject: (proposalId: string) => void;
  onUpdateProposal: (proposalId: string, edits: ProposalEdits) => Promise<boolean>;
}

export function ConversationMessage({
  message,
  busyProposalId,
  onApprove,
  onReject,
  onUpdateProposal,
}: ConversationMessageProps) {
  const isUser = message.role === "user";
  const pending = message.memory_proposals.filter(
    (proposal) => proposal.status === "pending",
  );

  return (
    <div className={classNames("flex gap-3", isUser && "flex-row-reverse")}>
      <div
        className={classNames(
          "flex h-8 w-8 shrink-0 items-center justify-center rounded-full border",
          isUser
            ? "border-line bg-raised text-muted"
            : "border-transparent bg-accent-soft text-accent",
        )}
        aria-hidden="true"
      >
        {isUser ? <User className="h-4 w-4" /> : <Bot className="h-4 w-4" />}
      </div>

      <div className={classNames("min-w-0 max-w-[88%] space-y-2", isUser && "flex flex-col items-end")}>
        <div className="flex flex-wrap items-center gap-2 text-[10px] text-faint">
          <span className="font-medium text-muted">{isUser ? "You" : "MemoryMesh"}</span>
          <time dateTime={message.created_at} className="font-mono">
            {formatTime(message.created_at)}
          </time>
          {!isUser && message.intent && (
            <span className="rounded-full border border-line bg-surface px-1.5 py-0.5">
              {INTENT_LABEL[message.intent] ?? message.intent}
            </span>
          )}
        </div>

        <div
          className={classNames(
            "whitespace-pre-line rounded-lg border px-3.5 py-2.5 text-[13px] leading-6",
            isUser
              ? "border-transparent bg-accent-soft text-ink"
              : message.response_status === "error"
                ? "border-danger-soft bg-danger-soft text-danger"
                : "border-line bg-card text-muted",
          )}
        >
          {message.content}
        </div>

        {!isUser && <MemoryCitationList citations={message.citations} />}

        {!isUser && message.memory_proposals.length > 0 && (
          <div className="w-full">
            <p className="mb-1.5 text-[10px] font-medium uppercase tracking-[0.1em] text-faint">
              Memory proposals {pending.length > 0 ? `· ${pending.length} awaiting approval` : ""}
            </p>
            <ul className="space-y-2">
              {message.memory_proposals.map((proposal) => (
                <MemoryProposalCard
                  key={proposal.proposal_id}
                  proposal={proposal}
                  busy={busyProposalId === proposal.proposal_id}
                  onApprove={onApprove}
                  onReject={onReject}
                  onUpdate={onUpdateProposal}
                />
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
}
