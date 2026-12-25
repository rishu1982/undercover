import { type APIRequestContext, expect, test } from "@playwright/test";

async function decline(request: APIRequestContext, claimId: string) {
  await request.post(`/api/claims/${claimId}/start`);
  const response = await request.post(`/api/claims/${claimId}/decision`, {
    data: {
      decision: "decline",
      payout: 0,
      reason: "The wording doesn't cover this.",
      policy_section: "9. General exclusions",
    },
  });
  expect(response.ok()).toBe(true);
}

test("Reset puts a decided claim back to waiting", async ({
  page,
  request,
}) => {
  await decline(request, "CLM-1005");
  await page.goto("/");
  const row = page.getByRole("row").filter({ hasText: "CLM-1005" });
  await expect(row.getByText("Decided")).toBeVisible();
  await row.getByRole("button", { name: "Reset CLM-1005" }).click();
  await expect(page.getByRole("status")).toHaveText(
    "CLM-1005 is back to waiting.",
  );
  await expect(row.getByText("Waiting")).toBeVisible();
  await expect(
    row.getByRole("button", { name: "Process CLM-1005" }),
  ).toBeVisible();
});

test("Process and Process all ask the backend to queue claims", async ({
  page,
}) => {
  // The agent would call a model, so the queue requests are answered here.
  await page.route("**/api/claims/CLM-1006/process", (route) =>
    route.fulfill({ json: { queued: ["CLM-1006"] } }),
  );
  await page.route("**/api/queue/process", (route) =>
    route.fulfill({ json: { queued: ["CLM-1006", "CLM-1007"] } }),
  );
  await page.goto("/");

  const one = page.waitForRequest("**/api/claims/CLM-1006/process");
  await page.getByRole("button", { name: "Process CLM-1006" }).click();
  expect((await one).method()).toBe("POST");
  await expect(page.getByRole("status")).toHaveText(
    "Queued CLM-1006 for the agent.",
  );

  const all = page.waitForRequest("**/api/queue/process");
  await page.getByRole("button", { name: "Process all" }).click();
  expect((await all).method()).toBe("POST");
  await expect(page.getByRole("status")).toHaveText(
    "Queued 2 claims for the agent.",
  );
});

test("Reset all puts every claim back to waiting", async ({
  page,
  request,
}) => {
  await decline(request, "CLM-1007");
  await request.post("/api/claims/CLM-1008/start");
  await page.goto("/");
  page.once("dialog", (dialog) => void dialog.accept());
  await page.getByRole("button", { name: "Reset all" }).click();
  await expect(page.getByRole("status")).toHaveText(
    "25 claims back to waiting.",
  );
  await expect(
    page.getByRole("button", { name: /^Waiting\s*25$/ }),
  ).toBeVisible();
});
