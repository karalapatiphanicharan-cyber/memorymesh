import { useCallback, useEffect, useRef, useState } from "react";
import { toErrorMessage } from "../services/api";
import * as conversationService from "../services/conversationService";
import type {
  ConversationMessage,
  ConversationSummary,
  MemoryProposal,
  ProposalEdits,
} from "../types/chat";

function newClientMessageId(): string {
  const random = Math.random().toString(36).slice(2, 10);
  return `chat-${Date.now()}-${random}`;
}

function optimisticMessage(
  conversationId: string,
  content: string,
): ConversationMessage {
  return {
    message_id: `local-${newClientMessageId()}`,
    conversation_id: conversationId,
    role: "user",
    content,
    created_at: new Date().toISOString(),
    response_status: "ok",
    citations: [],
    memory_proposals: [],
  };
}

export interface UseChatSessionResult {
  conversations: ConversationSummary[];
  activeId: string | null;
  activeConversation: ConversationSummary | null;
  messages: ConversationMessage[];
  isLoadingList: boolean;
  isLoadingMessages: boolean;
  isSending: boolean;
  error: string | null;
  create: () => Promise<string | null>;
  select: (conversationId: string) => Promise<void>;
  rename: (conversationId: string, title: string) => Promise<boolean>;
  archive: (conversationId: string) => Promise<boolean>;
  remove: (conversationId: string) => Promise<boolean>;
  send: (text: string) => Promise<boolean>;
  approve: (proposalId: string, decision?: string) => Promise<boolean>;
  reject: (proposalId: string, reason?: string) => Promise<boolean>;
  updateProposal: (proposalId: string, edits: ProposalEdits) => Promise<boolean>;
  reload: () => Promise<void>;
  clearError: () => void;
}

/**
 * Server-backed conversation state. The backend owns the transcript; this hook
 * optimistically appends the user's turn, then replaces the log with the stored
 * history after the reply so ordering, citations and proposal states are exact.
 */
export function useChatSession(): UseChatSessionResult {
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ConversationMessage[]>([]);
  const [isLoadingList, setIsLoadingList] = useState(true);
  const [isLoadingMessages, setIsLoadingMessages] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const activeRef = useRef<string | null>(null);
  const sendingRef = useRef(false);

  useEffect(() => {
    activeRef.current = activeId;
  }, [activeId]);

  const loadHistory = useCallback(async (conversationId: string, notify = true) => {
    setIsLoadingMessages(true);
    try {
      const history = await conversationService.getHistory(conversationId);
      if (activeRef.current === conversationId) {
        setMessages(history.items);
        setConversations((current) =>
          current.map((item) =>
            item.conversation_id === conversationId ? history.conversation : item,
          ),
        );
      }
      return history;
    } catch (cause) {
      if (notify) setError(toErrorMessage(cause));
      return null;
    } finally {
      setIsLoadingMessages(false);
    }
  }, []);

  const reloadList = useCallback(async () => {
    setIsLoadingList(true);
    try {
      const items = await conversationService.listConversations();
      setConversations(items);
      return items;
    } catch (cause) {
      setError(toErrorMessage(cause));
      return [];
    } finally {
      setIsLoadingList(false);
    }
  }, []);

  const select = useCallback(
    async (conversationId: string) => {
      activeRef.current = conversationId;
      setActiveId(conversationId);
      setMessages([]);
      setError(null);
      await loadHistory(conversationId);
    },
    [loadHistory],
  );

  useEffect(() => {
    let cancelled = false;
    (async () => {
      const items = await reloadList();
      if (cancelled) return;
      const first = items[0];
      if (first) {
        await select(first.conversation_id);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [reloadList, select]);

  const create = useCallback(async () => {
    setError(null);
    try {
      const created = await conversationService.createConversation();
      setConversations((current) => [created, ...current]);
      activeRef.current = created.conversation_id;
      setActiveId(created.conversation_id);
      setMessages([]);
      return created.conversation_id;
    } catch (cause) {
      setError(toErrorMessage(cause));
      return null;
    }
  }, []);

  const rename = useCallback(async (conversationId: string, title: string) => {
    const trimmed = title.trim();
    if (!trimmed) return false;
    setError(null);
    try {
      const updated = await conversationService.renameConversation(
        conversationId,
        trimmed,
      );
      setConversations((current) =>
        current.map((item) =>
          item.conversation_id === conversationId ? updated : item,
        ),
      );
      return true;
    } catch (cause) {
      setError(toErrorMessage(cause));
      return false;
    }
  }, []);

  const archive = useCallback(
    async (conversationId: string) => {
      setError(null);
      try {
        await conversationService.archiveConversation(conversationId);
        setConversations((current) =>
          current.filter((item) => item.conversation_id !== conversationId),
        );
        if (activeRef.current === conversationId) {
          activeRef.current = null;
          setActiveId(null);
          setMessages([]);
        }
        return true;
      } catch (cause) {
        setError(toErrorMessage(cause));
        return false;
      }
    },
    [],
  );

  const remove = useCallback(async (conversationId: string) => {
    setError(null);
    try {
      await conversationService.deleteConversation(conversationId);
      setConversations((current) =>
        current.filter((item) => item.conversation_id !== conversationId),
      );
      if (activeRef.current === conversationId) {
        activeRef.current = null;
        setActiveId(null);
        setMessages([]);
      }
      return true;
    } catch (cause) {
      setError(toErrorMessage(cause));
      return false;
    }
  }, []);

  const send = useCallback(
    async (text: string) => {
      const trimmed = text.trim();
      if (!trimmed || sendingRef.current) return false;
      setError(null);

      let conversationId = activeRef.current;
      if (!conversationId) {
        conversationId = await create();
        if (!conversationId) return false;
      }

      sendingRef.current = true;
      setIsSending(true);
      const clientMessageId = newClientMessageId();
      setMessages((current) => [
        ...current,
        optimisticMessage(conversationId as string, trimmed),
      ]);

      try {
        await conversationService.sendMessage(
          conversationId,
          trimmed,
          clientMessageId,
        );
        await loadHistory(conversationId, false);
        await reloadList();
        return true;
      } catch (cause) {
        setError(toErrorMessage(cause));
        await loadHistory(conversationId, false);
        return false;
      } finally {
        sendingRef.current = false;
        setIsSending(false);
      }
    },
    [create, loadHistory, reloadList],
  );

  const applyProposalResult = useCallback(async () => {
    const conversationId = activeRef.current;
    if (conversationId) {
      await loadHistory(conversationId, false);
    }
    await reloadList();
  }, [loadHistory, reloadList]);

  const approve = useCallback(
    async (proposalId: string, decision?: string) => {
      setError(null);
      try {
        await conversationService.approveProposal(proposalId, decision);
        await applyProposalResult();
        return true;
      } catch (cause) {
        setError(toErrorMessage(cause));
        const conversationId = activeRef.current;
        if (conversationId) await loadHistory(conversationId, false);
        return false;
      }
    },
    [applyProposalResult, loadHistory],
  );

  const reject = useCallback(
    async (proposalId: string, reason?: string) => {
      setError(null);
      try {
        await conversationService.rejectProposal(proposalId, reason);
        await applyProposalResult();
        return true;
      } catch (cause) {
        setError(toErrorMessage(cause));
        return false;
      }
    },
    [applyProposalResult],
  );

  const updateProposal = useCallback(
    async (proposalId: string, edits: ProposalEdits) => {
      setError(null);
      try {
        const updated = await conversationService.updateProposal(
          proposalId,
          edits,
        );
        setMessages((current) =>
          current.map((message) => ({
            ...message,
            memory_proposals: message.memory_proposals.map((proposal) =>
              proposal.proposal_id === proposalId ? updated : proposal,
            ),
          })),
        );
        return true;
      } catch (cause) {
        setError(toErrorMessage(cause));
        return false;
      }
    },
    [],
  );

  const reload = useCallback(async () => {
    const items = await reloadList();
    const conversationId = activeRef.current ?? items[0]?.conversation_id ?? null;
    if (conversationId) {
      activeRef.current = conversationId;
      setActiveId(conversationId);
      await loadHistory(conversationId);
    }
  }, [loadHistory, reloadList]);

  const activeConversation =
    conversations.find((item) => item.conversation_id === activeId) ?? null;

  return {
    conversations,
    activeId,
    activeConversation,
    messages,
    isLoadingList,
    isLoadingMessages,
    isSending,
    error,
    create,
    select,
    rename,
    archive,
    remove,
    send,
    approve,
    reject,
    updateProposal,
    reload,
    clearError: () => setError(null),
  };
}

/** Exposed for tests: proposal helpers never mutate local memory state. */
export function proposalIsActionable(proposal: MemoryProposal): boolean {
  return proposal.status === "pending";
}
