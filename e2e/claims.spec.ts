import { type APIRequestContext, expect, test } from "@playwright/test";

async function decide(
  request: APIRequestContext,
  claimId: string,
  payout: number,
) {
  await request.post(`/api/claims/${claimId}/start`);
  await request.post(`/api/claims/${claimId}/steps`, {
    data: { kind: "tool_call", content: "get_claim" },
  });
  const response = await request.post(`/api/claims/${claimId}/decision`, {
    data: {
      decision: "approve",
      payout,
      reason: "The policy wording covers this claim.",
      policy_section: "5. Baggage and Personal Effects",
    },
  });
  expect(response.ok()).toBe(true);
}

test("a decided claim shows its decision, steps and payment", async ({
  page,
  request,
}) => {
  await decide(request, "CLM-1001", 420);
  await request.post("/api/claims/CLM-1001/pay", { data: { amount: 420 } });
  await request.post("/api/claims/CLM-1001/steps", {
    data: { kind: "reply", content: "I approved the claim." },
  });

  await page.goto("/");
  await page.getByRole("link", { name: "CLM-1001" }).click();
  await expect(page.getByText("Approved $420.00")).toBeVisible();
  await expect(
    page.getByText("The policy wording covers this claim."),
  ).toBeVisible();
  await expect(page.getByText("5. Baggage and Personal Effects")).toBeVisible();
  await expect(page.getByText(/^Paid \$420\.00 on/)).toBeVisible();
  await expect(page.getByText("get_claim")).toBeVisible();
  await expect(page.getByText("I approved the claim.")).toBeVisible();
});

test("steps appear while the agent works, without a reload", async ({
  page,
  request,
}) => {
  await request.post("/api/claims/CLM-1002/start");
  await page.goto("/#/claims/CLM-1002");
  await expect(
    page.getByText(/The agent is working on this claim/),
  ).toBeVisible();
  await expect(page.getByText("No steps yet.")).toBeVisible();

  await request.post("/api/claims/CLM-1002/steps", {
    data: { kind: "tool_call", content: "get_policy_wording" },
  });
  await expect(page.getByText("get_policy_wording")).toBeVisible();
});

test("a payout over $1,000 waits for a handler's sign-off", async ({
  page,
  request,
}) => {
  await decide(request, "CLM-1003", 2900);
  const blocked = await request.post("/api/claims/CLM-1003/pay", {
    data: { amount: 2900 },
  });
  expect(blocked.status()).toBe(403);

  await page.goto("/#/claims/CLM-1003");
  await expect(page.getByText("Waiting for sign-off")).toBeVisible();
  await expect(page.getByText(/waits for a handler's sign-off/)).toBeVisible();
  await page
    .getByLabel("Handler")
    .selectOption({ label: "Dana Whitfield, Senior Claims Handler" });
  await page
    .getByRole("button", { name: "Sign off and pay $2,900.00" })
    .click();
  await expect(
    page.getByText(/^Paid \$2,900\.00 on .*, signed off by Dana Whitfield$/),
  ).toBeVisible();
  await expect(page.getByText("Decided", { exact: true })).toBeVisible();
});
