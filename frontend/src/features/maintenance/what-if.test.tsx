import * as Tooltip from "@radix-ui/react-tooltip";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const post = vi.fn();
// Errors are simulated by a plain function rather than a rejecting vi.fn, whose result tracking
// leaves an extra unobserved promise that Vitest reports as unhandled.
let failWith: Error | null = null;
vi.mock("@/lib/api", async (orig) => ({
  ...(await orig<typeof import("@/lib/api")>()),
  api: { post: async (...a: unknown[]) => { if (failWith) throw failWith; return post(...a); } },
}));

import { WhatIf } from "@/features/maintenance/what-if";

const renderForm = () => render(<Tooltip.Provider><WhatIf /></Tooltip.Provider>);

describe("WhatIf form", () => {
  beforeEach(() => { post.mockReset(); failWith = null; });

  it("blocks submission and shows field errors for invalid input", async () => {
    const user = userEvent.setup();
    renderForm();
    const torque = screen.getByLabelText("Torque (Nm)");
    await user.clear(torque);
    await user.type(torque, "200");
    await user.click(screen.getByRole("button", { name: /score conditions/i }));
    expect(await screen.findByText("Torque must be at most 150")).toBeInTheDocument();
    expect(post).not.toHaveBeenCalled();
  });

  it("submits valid values and renders the result with its disclaimer", async () => {
    post.mockResolvedValue({ data: { probability: 0.62, risk_level: "high", threshold: 0.41, contributing_factors: [], recommended_action: "Inspect cooling.", out_of_range_inputs: [], disclaimer: "Not a confirmed failure." } });
    const user = userEvent.setup();
    renderForm();
    await user.click(screen.getByRole("button", { name: /score conditions/i }));
    await waitFor(() => expect(post).toHaveBeenCalledWith("/maintenance/predict", expect.objectContaining({ torque_nm: 40, product_type: "M" })));
    expect(await screen.findByText("62%")).toBeInTheDocument();
    expect(screen.getByText("Inspect cooling.")).toBeInTheDocument();
    expect(screen.getByText("Not a confirmed failure.")).toBeInTheDocument();
  });

  it("shows API errors instead of a fake result", async () => {
    failWith = new Error("Model artifact not found.");
    const user = userEvent.setup();
    renderForm();
    await user.click(screen.getByRole("button", { name: /score conditions/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Model artifact not found.");
    expect(screen.queryByText("Recommended action")).not.toBeInTheDocument();
  });
});
