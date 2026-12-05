import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { makeProposal } from "../../test/fixtures";
import { MemoryProposalCard } from "./MemoryProposalCard";

function setup(
  overrides: Partial<React.ComponentProps<typeof MemoryProposalCard>> = {},
) {
  const props = {
    proposal: makeProposal(),
    busy: false,
    onApprove: vi.fn(),
    onReject: vi.fn(),
    onUpdate: vi.fn().mockResolvedValue(true),
    ...overrides,
  };
  render(
    <MemoryRouter>
      <ul>
        <MemoryProposalCard {...props} />
      </ul>
    </MemoryRouter>,
  );
  return props;
}

describe("MemoryProposalCard", () => {
  it("shows the extracted fields and approves only on click", async () => {
    const props = setup();
    expect(screen.getByText("Rust")).toBeInTheDocument();
    expect(screen.getByText("Programming Language")).toBeInTheDocument();
    expect(screen.getByText("Skills")).toBeInTheDocument();
    expect(props.onApprove).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: /approve & save/i }));
    expect(props.onApprove).toHaveBeenCalledWith("prop_1", undefined);
  });

  it("edits a proposal and saves it for re-analysis", async () => {
    const props = setup();
    await userEvent.click(screen.getByRole("button", { name: /^edit$/i }));
    const value = screen.getByLabelText("Proposal value");
    await userEvent.clear(value);
    await userEvent.type(value, "Rust 1.90");
    await userEvent.click(
      screen.getByRole("button", { name: /save & re-check conflicts/i }),
    );
    await waitFor(() =>
      expect(props.onUpdate).toHaveBeenCalledWith(
        "prop_1",
        expect.objectContaining({ value: "Rust 1.90" }),
      ),
    );
  });

  it("requires a second click before rejecting", async () => {
    const props = setup();
    await userEvent.click(screen.getByRole("button", { name: /^reject$/i }));
    expect(props.onReject).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: /confirm reject/i }));
    expect(props.onReject).toHaveBeenCalledWith("prop_1");
  });

  it("shows a duplicate without an approve action", () => {
    setup({
      proposal: makeProposal({
        status: "duplicate",
        message: "This information already appears to be stored.",
      }),
    });
    expect(screen.getByText(/already appears to be stored/i)).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /approve/i }),
    ).not.toBeInTheDocument();
  });

  it("shows conflict details for an update", () => {
    setup({
      proposal: makeProposal({
        kind: "update",
        decision: "REPLACE",
        conflict_type: "supersede",
        requires_review: true,
        explanation: "The new location supersedes the old one.",
        existing: [
          {
            memory_id: "mem_old",
            subject: "User",
            attribute: "Location",
            value: "Hyderabad",
            category: "Personal",
            status: "current",
          },
        ],
      }),
    });
    expect(screen.getByText(/conflicts with a stored memory/i)).toBeInTheDocument();
    expect(screen.getByText("Hyderabad")).toBeInTheDocument();
    expect(screen.getByText(/would become historical/i)).toBeInTheDocument();
  });

  it("confirms deletion before approving it", async () => {
    const props = setup({
      proposal: makeProposal({
        kind: "delete",
        proposed: null,
        target_memory: {
          memory_id: "mem_old",
          subject: "User",
          attribute: "Location",
          value: "Athens",
          category: "Personal",
          status: "current",
        },
      }),
    });
    await userEvent.click(screen.getByRole("button", { name: /confirm delete/i }));
    expect(props.onApprove).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Delete memory" }));
    expect(props.onApprove).toHaveBeenCalledWith("prop_1");
  });

  it("links an approved proposal to the stored memory", () => {
    setup({
      proposal: makeProposal({
        status: "approved",
        memory_id: "mem_new",
        message: "The new fact was stored.",
      }),
    });
    expect(screen.getByRole("link", { name: /open memory/i })).toHaveAttribute(
      "href",
      "/memories?memory=mem_new",
    );
  });
});
