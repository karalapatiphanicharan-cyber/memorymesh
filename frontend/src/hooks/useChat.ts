import { useCallback } from "react";
import * as chatService from "../services/chatService";
import type { RetrievalAnswerResponse } from "../types/retrieval";
import { useDatabase } from "./useDatabase";

/**
 * Conversation log only. Extraction and review state live in `useExtraction`,
 * so a message is appended once and the assistant's reply is created from the
 * API response rather than a canned script.
 */
export function useChat() {
  const { db, isLoading } = useDatabase();

  const appendUserMessage = useCallback((text: string) => {
    const trimmed = text.trim();
    if (!trimmed) return;
    chatService.appendMessage(chatService.createMessage("user", trimmed));
  }, []);

  const appendAssistantMessage = useCallback(
    (content: string, answer?: RetrievalAnswerResponse) => {
      chatService.appendMessage(
        chatService.createMessage("assistant", content, answer ? { answer } : undefined),
      );
    },
    [],
  );

  const clear = useCallback(() => {
    chatService.clearConversation();
  }, []);

  const startNew = useCallback(() => {
    chatService.startNewConversation();
  }, []);

  return {
    messages: db.messages,
    conversation: db.conversation,
    isLoading,
    appendUserMessage,
    appendAssistantMessage,
    clear,
    startNew,
  };
}
