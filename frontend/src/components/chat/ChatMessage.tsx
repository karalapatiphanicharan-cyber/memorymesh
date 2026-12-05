import { Bot, Cpu, Search, User } from "lucide-react";
import type { Message } from "../../types/message";
import { formatTime } from "../../utils/dateUtils";
import { classNames } from "../../utils/formatters";
import { RetrievedMemoryCard } from "../retrieval/RetrievedMemoryCard";

export function ChatMessage({ message }: { message: Message }) {
  const isUser = message.role === "user";
  const answer = message.answer;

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

      <div className={classNames("min-w-0 max-w-[85%] space-y-2", isUser && "flex flex-col items-end")}>
        <div className="flex items-center gap-2 text-[10px] text-faint">
          <span className="font-medium text-muted">{isUser ? "You" : "MemoryMesh"}</span>
          <time dateTime={message.created_at} className="font-mono">
            {formatTime(message.created_at)}
          </time>
        </div>

        <div
          className={classNames(
            "whitespace-pre-line rounded-lg border px-3.5 py-2.5 text-[13px] leading-6",
            isUser
              ? "border-transparent bg-accent-soft text-ink"
              : "border-line bg-card text-muted",
          )}
        >
          {message.content}
        </div>

        {answer && answer.evidence.length > 0 && (
          <div className="w-full space-y-1.5">
            <div className="flex flex-wrap items-center gap-2 text-[10px] text-faint">
              <span className="inline-flex items-center gap-1">
                {answer.answer_source === "ollama" ? (
                  <Cpu className="h-3 w-3" aria-hidden="true" />
                ) : (
                  <Search className="h-3 w-3" aria-hidden="true" />
                )}
                {answer.answer_source === "ollama"
                  ? `Local model · ${answer.embedding_model}`
                  : "Retrieval-based answer"}
              </span>
              <span>
                {answer.evidence.length} source{" "}
                {answer.evidence.length === 1 ? "memory" : "memories"}
              </span>
            </div>
            {answer.evidence.map((result) => (
              <RetrievedMemoryCard key={result.memory_id} result={result} compact />
            ))}
            <p className="text-[10px] leading-4 text-faint">{answer.confidence_note}</p>
          </div>
        )}
      </div>
    </div>
  );
}
