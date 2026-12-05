import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { makeCitation, makeMessage, makeProposal } from "../../test/fixtures";
import { ConversationWindow } from "./ConversationWindow";

function setup(overrides: Partial<React.ComponentProps<typeof ConversationWindow>> = {}) {
  const props = {
    title: "Assistant",
    messages: [],
    isLoading: false,
    isSending: false,
    error: null,
    busyProposalId: null,
    onSend: vi.fn(),
    onApprove: vi.fn(),
    onReject: vi.fn(),
    onUpdateProposal: vi.fn().mockResolvedValue(true),
    ...overrides,
  };
  render(
    <MemoryRouter>
      <ConversationWindow {...props} />
    </MemoryRouter>,
  );
  return props;
}

describe("ConversationWindow", () => {
  it("renders an empty state with working suggestions", async () => {
    const props = setup();
    expect(screen.getByText(/ask your memories/i)).toBeInTheDocument();
    await userEvent.click(
      screen.getByRole("button", { name: "Which university am I studying at?" }),
    );
    expect(props.onSend).toHaveBeenCalledWith("Which university am I studying at?");
  });

  it("shows a loading state", () => {
    setup({ isLoading: true });
    expect(screen.getByText(/loading conversation/i)).toBeInTheDocument();
  });

  it("shows an error banner without hiding the conversation", () => {
    setup({ error: "Cannot reach the MemoryMesh API." });
    expect(screen.getByRole("alert")).toHaveTextContent(/cannot reach/i);
  });

  it("shows a typing indicator while sending", () => {
    setup({ isSending: true });
    expect(screen.getByText(/thinking through your memories/i)).toBeInTheDocument();
  });

  it("renders citations and proposals inside the conversation", () => {
    setup({
      messages: [
        makeMessage({
          citations: [makeCitation()],
          memory_proposals: [makeProposal()],
        }),
      ],
    });
    expect(screen.getByText(/sources/i)).toBeInTheDocument();
    expect(screen.getByText("Berlin, Germany")).toBeInTheDocument();
    expect(screen.getByText(/memory proposals/i)).toBeInTheDocument();
    expect(screen.getByText("Rust")).toBeInTheDocument();
  });

  it("does not show a citation list for a user message", () => {
    setup({
      messages: [makeMessage({ role: "user", intent: null, content: "Hello" })],
    });
    expect(screen.queryByText(/^sources$/i)).not.toBeInTheDocument();
  });
});
