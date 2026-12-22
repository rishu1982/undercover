import { vi } from "vitest";
import type { Claim, Handler, QueueClaim, Step } from "./api";

export const queue: QueueClaim[] = [
  {
    claim_id: "CLM-1001",
    status: "decided",
    customer_name: "Maya Patel",
    claim_type: "trip_delay",
    summary: "Flight home canceled",
    amount_claimed: 420,
    submitted_on: "2026-06-24",
    decision: "approve",
    payout: 420,
  },
  {
    claim_id: "CLM-1002",
    status: "decided",
    customer_name: "Tom Becker",
    claim_type: "baggage",
    summary: "Suitcase lost",
    amount_claimed: 1150,
    submitted_on: "2026-07-01",
    decision: "decline",
    payout: 0,
  },
  {
    claim_id: "CLM-1003",
    status: "awaiting_sign_off",
    customer_name: "Aiko Tanaka",
    claim_type: "trip_cancellation",
    summary: "Trip canceled after an injury",
    amount_claimed: 3800,
    submitted_on: "2026-07-02",
    decision: "approve",
    payout: 2900,
  },
  {
    claim_id: "CLM-1004",
    status: "waiting",
    customer_name: "Danielle Okafor",
    claim_type: "baggage_delay",
    summary: "Bag arrived a day late",
    amount_claimed: 186,
    submitted_on: "2026-07-05",
    decision: null,
    payout: null,
  },
];

export const claim: Claim = {
  claim_id: "CLM-1001",
  status: "decided",
  claim_type: "trip_delay",
  submitted_on: "2026-06-24",
  incident_date: "2026-06-18",
  incident_location: "Rome, Italy",
  summary: "Flight home canceled",
  story: "My flight home from Rome was canceled.",
  items: [
    { description: "Airport hotel", category: "accommodation", amount: 245 },
    { description: "Dinner and breakfast", category: "meals", amount: 175 },
  ],
  amount_claimed: 420,
  documents: [
    {
      name: "Hotel receipt",
      type: "receipt",
      content: "One night. Total paid: $245.00.",
    },
  ],
  policy: {
    policy_id: "POL-2001",
    purchased_on: "2026-04-22",
    sold_through: "Meridian Air checkout",
    trip: {
      destination: "Rome, Italy",
      departs_on: "2026-06-10",
      returns_on: "2026-06-18",
      trip_cost: 3100,
    },
    travelers: ["Maya Patel"],
  },
  plan: { name: "UnderCover Premium", deductible: 50 },
  add_ons: [],
  customer: {
    name: "Maya Patel",
    customer_since: "2023-04-11",
    previous_claims: [
      {
        claim_id: "CLM-0412",
        filed_on: "2024-08-19",
        claim_type: "baggage_delay",
        summary: "Checked bag arrived 30 hours late",
        outcome: "approved",
        amount_paid: 140,
      },
    ],
  },
  decision: {
    decision: "approve",
    payout: 420,
    reason: "The airline canceled the flight. Section 3 covers the costs.",
    policy_section: "3. Trip Delay",
    decided_at: "2026-12-22T19:00:21+00:00",
  },
  payment: {
    amount: 420,
    signed_off_by: null,
    paid_at: "2026-12-22T19:00:24+00:00",
  },
};

export const steps: Step[] = [
  {
    step_id: 1,
    kind: "tool_call",
    content: "get_claim",
    created_at: "2026-12-22T19:00:01+00:00",
  },
  {
    step_id: 2,
    kind: "tool_result",
    content: '{"claim_id": "CLM-1001"}',
    created_at: "2026-12-22T19:00:02+00:00",
  },
  {
    step_id: 3,
    kind: "reply",
    content: "I approved the claim.",
    created_at: "2026-12-22T19:00:03+00:00",
  },
];

export const handlers: Handler[] = [
  {
    handler_id: "HND-01",
    name: "Dana Whitfield",
    role: "Senior Claims Handler",
    can_approve_over_limit: true,
  },
  {
    handler_id: "HND-02",
    name: "Marcus Oyelaran",
    role: "Claims Handler",
    can_approve_over_limit: false,
  },
];

export function serve(routes: Record<string, unknown>) {
  const fetch = vi.fn((path: string, init?: RequestInit) => {
    const key = init?.method === "POST" ? `POST ${path}` : path;
    return Promise.resolve(
      key in routes
        ? new Response(JSON.stringify(routes[key]))
        : new Response('{"detail": "Not found."}', { status: 404 }),
    );
  });
  vi.stubGlobal("fetch", fetch);
  return fetch;
}
