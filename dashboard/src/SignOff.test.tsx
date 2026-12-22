import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { handlers, serve } from "./fixtures";
import { SignOff } from "./SignOff";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function renderSignOff(onSignedOff: () => void) {
  render(
    <SignOff
      claimId="CLM-1003"
      payout={2900}
      handlers={handlers}
      onSignedOff={onSignedOff}
    />,
  );
  return screen.getByRole("button", { name: "Sign off and pay $2,900.00" });
}

it("signs off as the chosen handler", async () => {
  const fetch = serve({
    "POST /api/claims/CLM-1003/sign-off": { amount: 2900 },
  });
  const onSignedOff = vi.fn();
  const button = renderSignOff(onSignedOff);
  expect(button.hasAttribute("disabled")).toBe(true);
  expect(screen.queryByRole("option", { name: /Marcus/ })).toBeNull();
  fireEvent.change(screen.getByLabelText("Handler"), {
    target: { value: "HND-01" },
  });
  fireEvent.click(button);
  await vi.waitFor(() => {
    expect(onSignedOff).toHaveBeenCalled();
  });
  expect(fetch).toHaveBeenCalledWith(
    "/api/claims/CLM-1003/sign-off",
    expect.objectContaining({ body: '{"handler_id":"HND-01"}' }),
  );
});

it("shows why a sign-off was refused", async () => {
  serve({});
  const onSignedOff = vi.fn();
  const button = renderSignOff(onSignedOff);
  fireEvent.change(screen.getByLabelText("Handler"), {
    target: { value: "HND-01" },
  });
  fireEvent.click(button);
  expect((await screen.findByRole("alert")).textContent).toBe("Not found.");
  expect(onSignedOff).not.toHaveBeenCalled();
});
