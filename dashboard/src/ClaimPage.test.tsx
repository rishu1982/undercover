import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ClaimPage } from "./ClaimPage";
import { claim, handlers, serve } from "./fixtures";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows the claim in full with the decision and its reasons", async () => {
  serve({ "/api/claims/CLM-1001": claim });
  render(<ClaimPage claimId="CLM-1001" />);
  expect(await screen.findByText("Approved")).toBeDefined();
  expect(screen.getByText(/Section 3 covers the costs/)).toBeDefined();
  expect(screen.getByText("3. Trip Delay")).toBeDefined();
  expect(screen.getByText(/^Paid/).textContent).toBe(
    "Paid $420.00 on Dec 22, 2026",
  );
  expect(
    screen.getByText("My flight home from Rome was canceled."),
  ).toBeDefined();
  expect(screen.getByText("Airport hotel")).toBeDefined();
  expect(screen.getByText("Hotel receipt")).toBeDefined();
  expect(screen.getByText("UnderCover Premium")).toBeDefined();
  expect(screen.getByText("None")).toBeDefined();
  expect(screen.getByText(/Checked bag arrived 30 hours late/)).toBeDefined();
});

it("shows a payout waiting for sign-off", async () => {
  serve({
    "/api/claims/CLM-1003": {
      ...claim,
      claim_id: "CLM-1003",
      status: "awaiting_sign_off",
      add_ons: [{ add_on: "electronics_plus", name: "Electronics Plus" }],
      decision: { ...claim.decision, payout: 2900 },
      payment: null,
    },
  });
  render(<ClaimPage claimId="CLM-1003" />);
  expect(
    await screen.findByText(/waits for a handler's sign-off/),
  ).toBeDefined();
  expect(screen.getByText("$2,900.00")).toBeDefined();
  expect(screen.getByText("Electronics Plus")).toBeDefined();
});

it("shows a signed-off payment and a decline", async () => {
  serve({
    "/api/claims/CLM-1003": {
      ...claim,
      payment: { ...claim.payment, signed_off_by: "HND-01" },
    },
    "/api/handlers": handlers,
    "/api/claims/CLM-1002": {
      ...claim,
      decision: { ...claim.decision, decision: "decline", payout: 0 },
      payment: null,
    },
  });
  render(<ClaimPage claimId="CLM-1003" />);
  expect(await screen.findByText(/signed off by Dana Whitfield/)).toBeDefined();
  cleanup();
  render(<ClaimPage claimId="CLM-1002" />);
  expect(await screen.findByText("Declined")).toBeDefined();
  expect(screen.queryByText(/^Paid/)).toBeNull();
});

it("says when the agent hasn't decided yet", async () => {
  serve({
    "/api/claims/CLM-1004": {
      ...claim,
      status: "waiting",
      decision: null,
      payment: null,
      customer: { ...claim.customer, previous_claims: [] },
    },
    "/api/claims/CLM-1005": {
      ...claim,
      status: "in_progress",
      decision: null,
      payment: null,
    },
  });
  render(<ClaimPage claimId="CLM-1004" />);
  expect(
    await screen.findByText("The agent hasn't worked this claim yet."),
  ).toBeDefined();
  cleanup();
  render(<ClaimPage claimId="CLM-1005" />);
  expect(
    await screen.findByText("The agent hasn't decided yet."),
  ).toBeDefined();
});

it("says when the claim can't be loaded", async () => {
  serve({});
  render(<ClaimPage claimId="CLM-9999" />);
  expect(await screen.findByText("Can't load claim CLM-9999.")).toBeDefined();
});
