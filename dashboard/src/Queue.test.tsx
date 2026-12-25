import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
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

function row(claimId: string): HTMLElement {
  const cell = screen.getByRole("link", { name: claimId }).closest("tr");
  if (!cell) throw new Error(`no row for ${claimId}`);
  return cell;
}

it("offers the right action for each claim's state", async () => {
  const working = {
    ...queue[3],
    claim_id: "CLM-1005",
    status: "in_progress" as const,
  };
  const waiting = { ...queue[3], claim_id: "CLM-1006" };
  serve({
    "/api/claims": [...queue, working, waiting],
    "/api/queue": { queued: ["CLM-1006", "CLM-1002"] },
  });
  render(<Queue />);
  expect(
    await screen.findByRole("button", { name: "Process CLM-1004" }),
  ).toBeDefined();
  expect(
    within(row("CLM-1001")).getByRole("button", { name: "Reset CLM-1001" }),
  ).toBeDefined();
  expect(
    within(row("CLM-1003")).getByRole("button", { name: "Reset CLM-1003" }),
  ).toBeDefined();
  expect(within(row("CLM-1005")).getByText("Working")).toBeDefined();
  expect(await within(row("CLM-1002")).findByText("Working")).toBeDefined();
  const queuedButton = await within(row("CLM-1006")).findByRole("button", {
    name: "Queued",
  });
  expect(queuedButton.hasAttribute("disabled")).toBe(true);
});

it("processes one claim and resets another", async () => {
  const fetch = serve({
    "/api/claims": queue,
    "/api/queue": { queued: [] },
    "POST /api/claims/CLM-1004/process": { queued: ["CLM-1004"] },
    "POST /api/claims/CLM-1001/reset": {
      claim_id: "CLM-1001",
      status: "waiting",
    },
  });
  render(<Queue />);
  fireEvent.click(
    await screen.findByRole("button", { name: "Process CLM-1004" }),
  );
  expect((await screen.findByRole("status")).textContent).toBe(
    "Queued CLM-1004 for the agent.",
  );
  expect(fetch).toHaveBeenCalledWith(
    "/api/claims/CLM-1004/process",
    expect.objectContaining({ method: "POST" }),
  );
  await vi.waitFor(() => {
    expect(
      screen
        .getByRole("button", { name: "Reset CLM-1001" })
        .hasAttribute("disabled"),
    ).toBe(false);
  });
  fireEvent.click(screen.getByRole("button", { name: "Reset CLM-1001" }));
  await vi.waitFor(() => {
    expect(screen.getByRole("status").textContent).toBe(
      "CLM-1001 is back to waiting.",
    );
  });
});

it("processes every waiting claim", async () => {
  serve({
    "/api/claims": queue,
    "/api/queue": { queued: [] },
    "POST /api/queue/process": { queued: ["CLM-1004"] },
  });
  render(<Queue />);
  fireEvent.click(await screen.findByRole("button", { name: "Process all" }));
  expect((await screen.findByRole("status")).textContent).toBe(
    "Queued 1 claim for the agent.",
  );
});

it("resets every claim only after the handler confirms", async () => {
  const fetch = serve({
    "/api/claims": queue,
    "/api/queue": { queued: [] },
    "POST /api/queue/reset": { reset: 4 },
  });
  const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
  render(<Queue />);
  fireEvent.click(await screen.findByRole("button", { name: "Reset all" }));
  expect(confirm).toHaveBeenCalled();
  expect(fetch).not.toHaveBeenCalledWith("/api/queue/reset", expect.anything());

  confirm.mockReturnValue(true);
  fireEvent.click(screen.getByRole("button", { name: "Reset all" }));
  expect((await screen.findByRole("status")).textContent).toBe(
    "4 claims back to waiting.",
  );
  confirm.mockRestore();
});

it("shows why an action was refused", async () => {
  serve({ "/api/claims": queue, "/api/queue": { queued: [] } });
  render(<Queue />);
  fireEvent.click(
    await screen.findByRole("button", { name: "Process CLM-1004" }),
  );
  expect((await screen.findByRole("alert")).textContent).toBe("Not found.");
});

it("holds the queue buttons while the agent has claims queued", async () => {
  serve({ "/api/claims": queue, "/api/queue": { queued: ["CLM-1004"] } });
  render(<Queue />);
  await screen.findByRole("button", { name: "Queued" });
  expect(
    screen
      .getByRole("button", { name: "Process all" })
      .hasAttribute("disabled"),
  ).toBe(true);
  expect(
    screen.getByRole("button", { name: "Reset all" }).hasAttribute("disabled"),
  ).toBe(true);
});
