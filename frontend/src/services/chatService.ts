import type { ExtractionResponse } from "../types/candidate";
import type { Conversation, Message } from "../types/message";
import { createId, getDatabase, writeDatabase } from "./store";

/**
 * Chat messages are a local conversation log. The facts inside them come from
 * the extraction API; this module never invents a reply or a stored memory.
 */

export function createMessage(
  role: Message["role"],
  content: string,
  extra?: Partial<Message>,
): Message {
  return {
    message_id: createId("msg"),
    role,
    content,
    created_at: new Date().toISOString(),
    ...extra,
  };
}

export function appendMessage(message: Message): void {
  writeDatabase((current) => ({
    ...current,
    messages: [...current.messages, message],
    conversation: {
      ...current.conversation,
      message_count: current.conversation.message_count + 1,
    },
  }));
}

/** Describe an extraction result without claiming more than the API returned. */
export function buildExtractionReply(response: ExtractionResponse): string {
  const method =
    response.extraction_method === "ollama"
      ? `the local model${response.model ? ` (${response.model})` : ""}`
      : "the deterministic rule extractor";

  if (response.candidate_count === 0) {
    return (
      response.message ??
      "I could not find a supported fact in that message. Try a direct statement such as “I know Python” or “I work at Google”."
    );
  }

  const count = response.candidate_count;
  return (
    `I found ${count} candidate ${count === 1 ? "fact" : "facts"} using ${method}. ` +
    "Nothing is saved yet — review the extraction below and approve only what is correct. " +
    "Approved facts are written through the memory service with their source text attached."
  );
}

export async function getConversationHistory(): Promise<Message[]> {
  return getDatabase().messages;
}

export async function getConversation(): Promise<Conversation> {
  return getDatabase().conversation;
}

export function clearConversation(): void {
  writeDatabase((current) => ({
    ...current,
    messages: [],
    conversation: { ...current.conversation, message_count: 0 },
  }));
}

export function startNewConversation(): void {
  writeDatabase((current) => ({
    ...current,
    messages: [],
    conversation: {
      conversation_id: createId("conv"),
      title: "New conversation",
      started_at: new Date().toISOString(),
      message_count: 0,
    },
  }));
}
