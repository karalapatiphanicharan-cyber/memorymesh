import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { makeConversation } from "../../test/fixtures";
import { ConversationSidebar } from "./ConversationSidebar";

const conversations = [
  makeConversation(),
  makeConversation({
    conversation_id: "conv_2",
    title: "Skills overview",
    message_count: 0,
    last_message_preview: null,
  }),
];

function setup(overrides: Partial<React.ComponentProps<typeof ConversationSidebar>> = {}) {
  const props = {
    conversations,
    activeId: "conv_1",
    isLoading: false,
    onCreate: vi.fn(),
    onSelect: vi.fn(),
    onRename: vi.fn().mockResolvedValue(true),
    onArchive: vi.fn().mockResolvedValue(true),
    onDelete: vi.fn().mockResolvedValue(true),
    ...overrides,
  };
  render(<ConversationSidebar {...props} />);
  return props;
}

describe("ConversationSidebar", () => {
  it("starts a new conversation", async () => {
    const props = setup();
    await userEvent.click(screen.getByRole("button", { name: /new conversation/i }));
    expect(props.onCreate).toHaveBeenCalledTimes(1);
  });

  it("switches the active conversation", async () => {
    const props = setup();
    await userEvent.click(screen.getByText("Skills overview"));
    expect(props.onSelect).toHaveBeenCalledWith("conv_2");
  });

  it("renames a conversation through the inline editor", async () => {
    const props = setup();
    await userEvent.click(
      screen.getByRole("button", { name: "Rename Which university?" }),
    );
    const input = screen.getByLabelText("Conversation title");
    await userEvent.clear(input);
    await userEvent.type(input, "Degree plans{Enter}");
    await waitFor(() =>
      expect(props.onRename).toHaveBeenCalledWith("conv_1", "Degree plans"),
    );
  });

  it("archives a conversation without deleting memories", async () => {
    const props = setup();
    await userEvent.click(
      screen.getByRole("button", { name: "Archive Which university?" }),
    );
    expect(props.onArchive).toHaveBeenCalledWith("conv_1");
  });

  it("confirms before deleting a conversation", async () => {
    const props = setup();
    await userEvent.click(
      screen.getByRole("button", { name: "Delete Which university?" }),
    );
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(props.onDelete).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Delete conversation" }));
    await waitFor(() => expect(props.onDelete).toHaveBeenCalledWith("conv_1"));
  });

  it("shows the empty state", () => {
    setup({ conversations: [], activeId: null });
    expect(screen.getByText(/no conversations yet/i)).toBeInTheDocument();
  });
});
