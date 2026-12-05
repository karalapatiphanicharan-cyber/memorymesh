import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { makeConversation, makeMessage, makeProposal } from "../test/fixtures";
import * as conversationService from "../services/conversationService";
import { useChatSession } from "./useChatSession";

vi.mock("../services/conversationService", () => ({
  listConversations: vi.fn(),
  getHistory: vi.fn(),
  createConversation: vi.fn(),
  getConversation: vi.fn(),
  renameConversation: vi.fn(),
  archiveConversation: vi.fn(),
  deleteConversation: vi.fn(),
  sendMessage: vi.fn(),
  getConversationProposals: vi.fn(),
  approveProposal: vi.fn(),
  rejectProposal: vi.fn(),
  updateProposal: vi.fn(),
}));

const conversation = makeConversation();
const history = {
  conversation,
  items: [makeMessage()],
  total: 1,
  page: 1,
  limit: 100,
  pages: 1,
};

const service = vi.mocked(conversationService);

beforeEach(() => {
  service.listConversations.mockResolvedValue([conversation]);
  service.getHistory.mockResolvedValue(history);
  service.createConversation.mockResolvedValue(
    makeConversation({ conversation_id: "conv_new", title: "New conversation", message_count: 0 }),
  );
  service.sendMessage.mockResolvedValue({
    conversation_id: conversation.conversation_id,
    message_id: "msg_new",
    user_message_id: "msg_user",
    response: "You live in Berlin.",
    intent: "ASK_MEMORY",
    citations: [],
    memory_proposals: [],
    requires_confirmation: false,
    requires_clarification: false,
    answer_source: "retrieval_fallback",
    deduplicated: false,
  });
  service.approveProposal.mockResolvedValue({
    proposal: makeProposal({ status: "approved", memory_id: "mem_new" }),
    message: "Applied.",
    memory_id: "mem_new",
    affected_memory_ids: ["mem_new"],
    conflict_ids: [],
  });
});

describe("useChatSession", () => {
  it("loads the most recent conversation and its messages", async () => {
    const { result } = renderHook(() => useChatSession());
    await waitFor(() => expect(result.current.activeId).toBe("conv_1"));
    expect(result.current.messages).toHaveLength(1);
    expect(result.current.activeConversation?.title).toBe("Which university?");
  });

  it("creates and switches to a new conversation", async () => {
    const { result } = renderHook(() => useChatSession());
    await waitFor(() => expect(result.current.activeId).toBe("conv_1"));

    await act(async () => {
      await result.current.create();
    });

    expect(service.createConversation).toHaveBeenCalled();
    expect(result.current.activeId).toBe("conv_new");
    expect(result.current.messages).toHaveLength(0);
  });

  it("sends a message with a client id and reloads stored history", async () => {
    service.getHistory
      .mockResolvedValueOnce(history)
      .mockResolvedValueOnce({
        ...history,
        items: [
          history.items[0],
          makeMessage({ message_id: "msg_user", role: "user", content: "Where do I live?" }),
          makeMessage({ message_id: "msg_reply", content: "You live in Berlin." }),
        ],
        total: 3,
      });

    const { result } = renderHook(() => useChatSession());
    await waitFor(() => expect(result.current.activeId).toBe("conv_1"));

    await act(async () => {
      await result.current.send("Where do I live?");
    });

    expect(service.sendMessage).toHaveBeenCalledWith(
      "conv_1",
      "Where do I live?",
      expect.stringMatching(/^chat-/),
    );
    expect(result.current.messages).toHaveLength(3);
    expect(result.current.error).toBeNull();
    expect(result.current.isSending).toBe(false);
  });

  it("surfaces a send failure without claiming success", async () => {
    service.sendMessage.mockRejectedValueOnce(new Error("API is offline"));
    const { result } = renderHook(() => useChatSession());
    await waitFor(() => expect(result.current.activeId).toBe("conv_1"));

    await act(async () => {
      const ok = await result.current.send("Where do I live?");
      expect(ok).toBe(false);
    });

    expect(result.current.error).toBe("API is offline");
    expect(service.sendMessage).toHaveBeenCalledTimes(1);
  });

  it("refreshes history after a proposal approval", async () => {
    const { result } = renderHook(() => useChatSession());
    await waitFor(() => expect(result.current.activeId).toBe("conv_1"));
    const callsBefore = service.getHistory.mock.calls.length;

    await act(async () => {
      await result.current.approve("prop_1");
    });

    expect(service.approveProposal).toHaveBeenCalledWith("prop_1", undefined);
    expect(service.getHistory.mock.calls.length).toBeGreaterThan(callsBefore);
  });

  it("selects a different conversation", async () => {
    const second = makeConversation({ conversation_id: "conv_2", title: "Second" });
    service.listConversations.mockResolvedValue([conversation, second]);
    const { result } = renderHook(() => useChatSession());
    await waitFor(() => expect(result.current.activeId).toBe("conv_1"));

    await act(async () => {
      await result.current.select("conv_2");
    });

    expect(result.current.activeId).toBe("conv_2");
  });
});
