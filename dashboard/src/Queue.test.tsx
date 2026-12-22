import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { queue, serve } from "./fixtures";
import { Queue } from "./Queue";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("lists the queue with each claim's state and decision", async () => {
  serve({ "/api/claims": queue });
  render(<Queue />);
  const row = (await screen.findByText("CLM-1001")).closest("tr");
  if (!row) throw new Error("no row for CLM-1001");
  expect(within(row).getByText("Maya Patel")).toBeDefined();
  expect(within(row).getByText("Trip delay")).toBeDefined();
  expect(within(row).getByText("Jun 24, 2026")).toBeDefined();
  expect(within(row).getByText("$420.00")).toBeDefined();
  expect(within(row).getByText("Decided")).toBeDefined();
  expect(within(row).getByText("Approved, $420.00")).toBeDefined();
  expect(screen.getByText("Declined")).toBeDefined();
  expect(screen.getByText("Approved, $2,900.00")).toBeDefined();
  expect(
    screen.getByRole("link", { name: "CLM-1004" }).getAttribute("href"),
  ).toBe("#/claims/CLM-1004");
});

it("filters by state", async () => {
  serve({ "/api/claims": queue });
  render(<Queue />);
  await screen.findByText("CLM-1001");
  screen.getByRole("button", { name: /Waiting for sign-off/ }).click();
  expect(await screen.findByText("CLM-1003")).toBeDefined();
  expect(screen.queryByText("CLM-1001")).toBeNull();
  screen.getByRole("button", { name: /^Waiting\s*1$/ }).click();
  expect(await screen.findByText("CLM-1004")).toBeDefined();
  expect(screen.queryByText("CLM-1003")).toBeNull();
  screen.getByRole("button", { name: /^All/ }).click();
  expect(await screen.findByText("CLM-1001")).toBeDefined();
});

it("says when the backend can't be reached", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
  render(<Queue />);
  expect(await screen.findByText("Can't reach the backend.")).toBeDefined();
});
