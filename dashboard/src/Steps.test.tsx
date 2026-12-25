import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { serve, steps } from "./fixtures";
import { Steps } from "./Steps";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows each step the agent took", async () => {
  const long = { ...steps[1], step_id: 4, content: "word ".repeat(40) };
  serve({ "/api/claims/CLM-1001/steps": [...steps, long] });
  render(<Steps claimId="CLM-1001" status="decided" />);
  expect(await screen.findByText("get_claim")).toBeDefined();
  expect(screen.getAllByText("Result")).toHaveLength(2);
  expect(screen.getByText("I approved the claim.")).toBeDefined();
  expect(screen.getByText(/^word word .*…$/)).toBeDefined();
  expect(screen.queryByText(/working on this claim/)).toBeNull();
});

it("says when the agent is working and has no steps yet", async () => {
  serve({ "/api/claims/CLM-1002/steps": [] });
  render(<Steps claimId="CLM-1002" status="in_progress" />);
  expect(await screen.findByText("No steps yet.")).toBeDefined();
  expect(screen.getByText(/The agent is working on this claim/)).toBeDefined();
});

it("shows why the agent stopped", async () => {
  serve({
    "/api/claims/CLM-1003/steps": [
      { ...steps[2], kind: "error", content: "The agent stopped: no credits" },
    ],
  });
  render(<Steps claimId="CLM-1003" status="waiting" />);
  expect(await screen.findByText("Stopped")).toBeDefined();
  expect(screen.getByText(/The agent stopped: no credits/)).toBeDefined();
});
