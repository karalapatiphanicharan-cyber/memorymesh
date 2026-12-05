import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Button } from "../components/common/Button";
import { ConfirmDialog } from "../components/common/ConfirmDialog";
import { PageHeader } from "../components/common/PageHeader";
import { Tabs } from "../components/common/Tabs";
import { useToast } from "../components/common/Toast";
import { ChatSidebar } from "../components/chat/ChatSidebar";
import { ChatWindow } from "../components/chat/ChatWindow";
import { ConversationSidebar } from "../components/chat/ConversationSidebar";
import { ConversationWindow } from "../components/chat/ConversationWindow";
import { PageContainer } from "../components/layout/PageContainer";
import { useChat } from "../hooks/useChat";
import { useChatSession } from "../hooks/useChatSession";
import { useExtraction } from "../hooks/useExtraction";
import { buildExtractionReply } from "../services/chatService";
import type { DecisionType, ProposalEdits } from "../types/chat";
import type { DecisionType as Phase5Decision } from "../types/reasoning";

type ChatMode = "assistant" | "capture";

const CAPTURE_PROMPTS = [
  "I am learning Java and Python.",
  "I work at Google and live in Berlin.",
  "I am currently building an AI chatbot.",
];


export function ChatPage() {
  const session = useChatSession();
  const { messages, appendUserMessage, appendAssistantMessage, clear, startNew } = useChat();
  const extraction = useExtraction();
  const { notify } = useToast();
  const navigate = useNavigate();
  const [confirmClear, setConfirmClear] = useState(false);
  const [mode, setMode] = useState<ChatMode>("assistant");
  const [busyProposalId, setBusyProposalId] = useState<string | null>(null);

  // ---------------------------------------------------------------- assistant
  const handleAssistantSend = async (text: string) => {
    if (session.isSending) return;
    const ok = await session.send(text);
    if (!ok) {
      notify({
        tone: "error",
        title: "Message not completed",
        description: "Check the backend connection and try again. Nothing was saved.",
      });
    }
  };

  const handleApprove = async (proposalId: string, decision?: DecisionType) => {
    setBusyProposalId(proposalId);
    try {
      const ok = await session.approve(proposalId, decision);
      notify(
        ok
          ? {
              tone: "success",
              title: "Proposal applied",
              description:
                "The backend confirmed the change. Memory history and embeddings were updated.",
            }
          : {
              tone: "error",
              title: "Proposal not applied",
              description: "The API rejected or failed the approval. Nothing was assumed.",
            },
      );
    } finally {
      setBusyProposalId(null);
    }
  };

  const handleRejectProposal = async (proposalId: string) => {
    setBusyProposalId(proposalId);
    try {
      const ok = await session.reject(proposalId);
      notify(
        ok
          ? {
              tone: "info",
              title: "Proposal rejected",
              description: "No memory was created or changed.",
            }
          : {
              tone: "error",
              title: "Rejection failed",
              description: "The backend did not confirm the rejection.",
            },
      );
    } finally {
      setBusyProposalId(null);
    }
  };

  const handleUpdateProposal = async (proposalId: string, edits: ProposalEdits) => {
    setBusyProposalId(proposalId);
    try {
      const ok = await session.updateProposal(proposalId, edits);
      if (!ok) {
        notify({
          tone: "error",
          title: "Edit not saved",
          description: "The server rejected the edit or could not re-run the analysis.",
        });
      }
      return ok;
    } finally {
      setBusyProposalId(null);
    }
  };

  // ------------------------------------------------------------ legacy capture
  const handleExtract = async (text: string) => {
    if (extraction.isExtracting) return;
    appendUserMessage(text);
    const response = await extraction.extract(text);
    if (response) appendAssistantMessage(buildExtractionReply(response));
  };

  const handleSend = (text: string) => {
    if (mode === "assistant") {
      void handleAssistantSend(text);
    } else {
      void handleExtract(text);
    }
  };

  const handleAnalyze = async (candidateId: string) => {
    const analysis = await extraction.analyzeCandidate(candidateId);
    if (analysis) {
      notify({
        tone: analysis.requires_review ? "info" : "success",
        title: analysis.requires_review ? "Manual review required" : "Decision ready",
        description: `Proposed ${analysis.decision} at ${Math.round(analysis.confidence * 100)}% confidence. Nothing has been written yet.`,
      });
    }
  };

  const handleResolve = async (candidateId: string, decision: Phase5Decision) => {
    const resolution = await extraction.resolveCandidate(candidateId, decision);
    if (resolution) {
      notify({
        tone: decision === "REJECT" ? "info" : "success",
        title: decision === "REJECT" ? "Candidate rejected" : `Applied ${decision}`,
        description: resolution.message,
      });
    }
  };

  const handleConfirm = async (candidateId: string) => {
    const resolution = await extraction.confirmCandidate(candidateId);
    if (resolution) {
      notify({
        tone: "success",
        title: `Applied ${resolution.analysis.decision}`,
        description: resolution.message,
      });
    }
  };

  const handleClarify = async (candidateId: string, clarification: string) => {
    const analysis = await extraction.clarifyCandidate(candidateId, clarification);
    if (analysis) {
      notify({
        tone: analysis.requires_review ? "info" : "success",
        title: "Clarification applied",
        description: `Re-analysed with a proposed ${analysis.decision}.`,
      });
    }
  };

  const handleReject = async (candidateId: string) => {
    const rejected = await extraction.rejectCandidate(candidateId);
    if (rejected) {
      notify({
        tone: "info",
        title: "Candidate rejected",
        description: "It is kept for audit and no memory was created.",
      });
    }
  };

  const handleClear = () => {
    clear();
    extraction.clear();
    setConfirmClear(false);
    notify({ tone: "info", title: "Conversation cleared", description: "The message history is empty." });
  };

  const handleNew = () => {
    startNew();
    extraction.clear();
    notify({
      tone: "info",
      title: "New conversation started",
      description: "A fresh review session is ready.",
    });
  };

  const handleNewAssistant = async () => {
    const created = await session.create();
    if (!created) {
      notify({
        tone: "error",
        title: "Could not create conversation",
        description: "The backend did not confirm the new conversation.",
      });
    }
  };

  const engineReady = extraction.status?.active_provider === "ollama";
  const engineLabel = !extraction.status
    ? "Checking extraction engine"
    : engineReady
      ? `Local model · ${extraction.status.model}`
      : "Rule fallback · local model unavailable";

  const busy = extraction.isExtracting;
  const prompts = CAPTURE_PROMPTS;

  return (
    <PageContainer width="wide">
      <PageHeader
        title="AI Memory Assistant"
        description={
          mode === "assistant"
            ? "Converse with your memory. Answers come only from stored memories; new facts become proposals you approve, edit or reject."
            : "Share something about yourself. Extracted facts wait for your review before they are stored."
        }
        eyebrow={
          <span className="inline-flex items-center gap-1.5 rounded-full border border-line bg-card px-2.5 py-1 text-[11px] text-muted">
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                mode === "assistant" ? "bg-accent" : engineReady ? "bg-success" : "bg-warning"
              }`}
              aria-hidden="true"
            />
            {mode === "assistant" ? "Multi-turn chat · cited evidence" : engineLabel}
          </span>
        }
        actions={
          <>
            <Button
              variant="secondary"
              size="md"
              icon={<Plus className="h-4 w-4" />}
              onClick={() => navigate("/memories?new=1")}
            >
              Add memory
            </Button>
            {mode === "assistant" ? (
              <Button
                variant="secondary"
                size="md"
                icon={<Plus className="h-4 w-4" />}
                onClick={() => void handleNewAssistant()}
              >
                New conversation
              </Button>
            ) : (
              <>
                <Button variant="secondary" size="md" icon={<Plus className="h-4 w-4" />} onClick={handleNew}>
                  New conversation
                </Button>
                <Button
                  variant="ghost"
                  size="md"
                  icon={<Trash2 className="h-4 w-4" />}
                  onClick={() => setConfirmClear(true)}
                  disabled={messages.length === 0}
                >
                  Clear
                </Button>
              </>
            )}
          </>
        }
      />

      <div className="mt-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Tabs
            variant="pill"
            ariaLabel="Chat mode"
            value={mode}
            onChange={(value) => setMode(value as ChatMode)}
            items={[
              { id: "assistant", label: "Assistant" },
              { id: "capture", label: "Capture a memory" },
            ]}
          />
          <p className="text-[10px] text-faint">
            {mode === "assistant"
              ? "Conversation history is not long-term memory; only approved proposals write."
              : "Facts are only stored after an approved conflict review."}
          </p>
        </div>

        {mode === "assistant" ? (
          <div className="grid gap-3 lg:grid-cols-[280px_minmax(0,1fr)]">
            <ConversationSidebar
              conversations={session.conversations}
              activeId={session.activeId}
              isLoading={session.isLoadingList}
              onCreate={() => void handleNewAssistant()}
              onSelect={(conversationId) => void session.select(conversationId)}
              onRename={session.rename}
              onArchive={session.archive}
              onDelete={session.remove}
            />
            <ConversationWindow
              title={session.activeConversation?.title ?? "New conversation"}
              messages={session.messages}
              isLoading={session.isLoadingMessages}
              isSending={session.isSending}
              error={session.error}
              busyProposalId={busyProposalId}
              onSend={(text) => void handleAssistantSend(text)}
              onApprove={(proposalId, decision) => void handleApprove(proposalId, decision)}
              onReject={(proposalId) => void handleRejectProposal(proposalId)}
              onUpdateProposal={handleUpdateProposal}
            />
          </div>
        ) : (
          <div className="grid gap-3 xl:grid-cols-[minmax(0,1fr)_336px]">
            <div className="space-y-3">
              <ChatWindow
                messages={messages}
                isTyping={busy}
                showExtraction
                onSend={handleSend}
                onAnalyze={handleAnalyze}
                onConfirm={handleConfirm}
                onResolve={handleResolve}
                onClarify={handleClarify}
                onReject={handleReject}
                extraction={extraction}
              />

              <div className="surface p-3">
                <p className="text-[10px] font-medium uppercase tracking-[0.1em] text-faint">
                  Try an example
                </p>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {prompts.map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      onClick={() => void handleExtract(prompt)}
                      disabled={busy}
                      className="rounded-full border border-line bg-surface px-2.5 py-1 text-[11px] text-muted transition-colors hover:border-line-strong hover:text-ink disabled:opacity-50"
                    >
                      {prompt}
                    </button>
                  ))}
                </div>
              </div>
            </div>

            <ChatSidebar messages={messages} status={extraction.status} meta={extraction.meta} mode="capture" />
          </div>
        )}
      </div>

      <ConfirmDialog
        open={confirmClear}
        title="Clear this conversation?"
        description="All messages in this local session and the current extraction preview will be removed. Candidates already processed stay in the review queue; stored memories are not affected."
        confirmLabel="Clear conversation"
        onConfirm={handleClear}
        onCancel={() => setConfirmClear(false)}
      />
    </PageContainer>
  );
}
