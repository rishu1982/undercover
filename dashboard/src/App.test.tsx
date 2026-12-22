import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "./App";
import { claim, queue, serve } from "./fixtures";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.location.hash = "";
});

function go(hash: string) {
  act(() => {
    window.location.hash = hash;
    window.dispatchEvent(new HashChangeEvent("hashchange"));
  });
}

it("moves between the queue, a claim and the instructions", async () => {
  serve({
    "/api/claims": queue,
    "/api/claims/CLM-1001": claim,
    "/api/instructions": { text: "You are the UnderCover Agent." },
  });
  render(<App />);
  expect(
    await screen.findByRole("heading", { name: "Claims queue" }),
  ).toBeDefined();

  go("#/claims/CLM-1001");
  expect(await screen.findByText("Back to the queue")).toBeDefined();

  go("#/instructions");
  expect(
    await screen.findByText("You are the UnderCover Agent."),
  ).toBeDefined();
  expect(screen.getByText(/Read only/)).toBeDefined();
  expect(
    screen
      .getByRole("link", { name: "Agent instructions" })
      .getAttribute("aria-current"),
  ).toBe("page");
});

it("says when the instructions can't be loaded", async () => {
  serve({});
  window.location.hash = "#/instructions";
  render(<App />);
  expect(await screen.findByText("Can't reach the backend.")).toBeDefined();
});
