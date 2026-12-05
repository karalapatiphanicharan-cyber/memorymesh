import { MessageSquare } from "lucide-react";
import { useEffect, useRef } from "react";
import type { UseExtractionResult } from "../../hooks/useExtraction";
import type { Message } from "../../types/message";
import type { DecisionType } from "../../types/reasoning";
import { ChatInput } from "./ChatInput";
import { ChatMessage } from "./ChatMessage";
import { ExtractionPreview } from "./ExtractionPreview";
import { TypingIndicator } from "./TypingIndicator";

const SUGGESTIONS = [
  "I am learning Java and Python.",
  "I work at Google and live in Berlin.",
  "I prefer dark themes.",
];

const QUESTION_SUGGESTIONS = [
  "Where am I studying?",
  "What was my previous project?",
  "Which university did I attend before?",
];

interface ChatWindowProps {
  messages: Message[];
  isTyping: boolean;
  showExtraction?: boolean;
  onSend: (text: string) => void;
  onAnalyze: (candidateId: string) => void;
  onConfirm: (candidateId: string) => void;
  onResolve: (candidateId: string, decision: DecisionType) => void;
  onClarify: (candidateId: string, clarification: string) => void;
  onReject: (candidateId: string) => void;
  extraction: UseExtractionResult;
}

export function ChatWindow({
  messages,
  isTyping,
  showExtraction = true,
  onSend,
  onAnalyze,
  onConfirm,
  onResolve,
  onClarify,
  onReject,
  extraction,
}: ChatWindowProps) {
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const container = scrollRef.current;
    if (container) container.scrollTop = container.scrollHeight;
  }, [messages.length, isTyping]);

  return (
    <div className="surface flex h-[calc(100vh-190px)] min-h-[520px] flex-col overflow-hidden">
      <div className="flex items-center justify-between gap-3 border-b border-line px-4 py-3">
        <div className="min-w-0">
          <h2 className="truncate text-[13px] font-medium text-ink">Conversation</h2>
                    <p className="truncate text-[11px] text-faint">
            {showExtraction
              ? "Local-first extraction · every candidate requires review"
              : "Local embeddings · answers cite the memories they used"}
          </p>
          </div>
          <span className="hidden rounded-full border border-line bg-surface px-2 py-0.5 text-[10px] text-muted sm:block">
            Phase 8
          </span>
      </div>

      <div ref={scrollRef} className="flex-1 space-y-5 overflow-y-auto px-4 py-5">
        {messages.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center text-center">
            <div className="flex h-11 w-11 items-center justify-center rounded-full border border-line bg-surface text-accent">
              <MessageSquare className="h-5 w-5" aria-hidden="true" />
            </div>
            <h3 className="mt-3 text-sm font-medium text-ink">
              {showExtraction ? "Start a memory conversation" : "Ask your memories"}
            </h3>
            <p className="mt-1 max-w-sm text-[12px] leading-5 text-muted">
              {showExtraction
                ? "Share a fact about yourself. MemoryMesh extracts candidate memories, shows you exactly what it found, and stores only the facts you approve."
                : "Ask a question in your own words. The answer is built only from stored memories that pass semantic retrieval, and every answer lists its sources."}
            </p>
            <div className="mt-4 flex flex-wrap justify-center gap-2">
              {(showExtraction ? SUGGESTIONS : QUESTION_SUGGESTIONS).map((suggestion) => (
                <button
                  key={suggestion}
                  type="button"
                  onClick={() => onSend(suggestion)}
                  disabled={isTyping}
                  className="rounded-full border border-line bg-surface px-3 py-1.5 text-[11px] text-muted transition-colors hover:border-line-strong hover:text-ink disabled:opacity-50"
                >
                  {suggestion}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((message) => <ChatMessage key={message.message_id} message={message} />)
        )}

        {isTyping && <TypingIndicator />}

        {showExtraction && (
          <ExtractionPreview
            candidates={extraction.candidates}
            meta={extraction.meta}
            isExtracting={extraction.isExtracting}
            error={extraction.error}
            busyCandidateId={extraction.busyCandidateId}
            onEdit={extraction.editCandidate}
            onAnalyze={onAnalyze}
            onConfirm={onConfirm}
            onResolve={onResolve}
            onClarify={onClarify}
            onReject={onReject}
          />
        )}
      </div>

      <ChatInput onSend={onSend} disabled={isTyping} />
    </div>
  );
}
