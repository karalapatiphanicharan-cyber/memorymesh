import type { RetrievalAnswerResponse } from "./retrieval";

export interface Message {
  message_id: string;
  role: "user" | "assistant";
  content: string;
  created_at: string;
  /** Present when the reply came from semantic retrieval. */
  answer?: RetrievalAnswerResponse;
}

export interface Conversation {
  conversation_id: string;
  title: string;
  started_at: string;
  message_count: number;
}

