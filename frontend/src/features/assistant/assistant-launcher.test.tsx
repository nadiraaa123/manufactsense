import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

let pathname = "/dashboard";
vi.mock("next/navigation", () => ({ usePathname: () => pathname }));

const status = { available: false, selected_model: null, suggestions: ["Which machine has the highest failure risk?"] };
vi.mock("@/lib/api", async (orig) => ({
  ...(await orig<typeof import("@/lib/api")>()),
  api: {
    get: async () => ({ data: status }),
    post: async () => { throw new Error("not used"); },
  },
}));

import { AssistantProvider } from "./assistant-context";
import { AssistantLauncher } from "./assistant-launcher";

const renderLauncher = () => render(<AssistantProvider><AssistantLauncher /></AssistantProvider>);

describe("AssistantLauncher", () => {
  beforeEach(() => {
    pathname = "/dashboard";
    // jsdom has neither matchMedia nor scrollIntoView.
    window.matchMedia ??= ((q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
    Element.prototype.scrollIntoView ??= () => {};
  });

  it("opens the panel from the icon and closes it with Escape, returning focus", async () => {
    const user = userEvent.setup();
    renderLauncher();
    const launcher = screen.getByRole("button", { name: "Open assistant" });
    expect(launcher).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();

    await user.click(launcher);
    expect(screen.getByRole("dialog", { name: "Operations assistant" })).toBeInTheDocument();
    expect(screen.getByLabelText("Your question")).toHaveFocus();
    expect(await screen.findByRole("button", { name: status.suggestions[0] })).toBeInTheDocument();

    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Open assistant" })).toHaveFocus();
  });

  it("toggles closed from the same icon", async () => {
    const user = userEvent.setup();
    renderLauncher();
    await user.click(screen.getByRole("button", { name: "Open assistant" }));
    const toggle = screen.getAllByRole("button", { name: "Close assistant" }).find((b) => b.getAttribute("aria-controls"));
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    await user.click(toggle!);
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("is hidden on the full assistant page", () => {
    pathname = "/assistant";
    renderLauncher();
    expect(screen.queryByRole("button", { name: "Open assistant" })).not.toBeInTheDocument();
  });
});
