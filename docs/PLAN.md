# Plan: the claims pilot

Six phases, each building on the last. The backend owns the data and the rules, the agent works only through the backend's API, and the dashboard shows what the backend holds.

## Key choices
- SQLite through Python's built-in `sqlite3`, no ORM: 25 claims don't need one. The database file is gitignored and seeded from `data/` the first time the backend starts.
- Only the business records go into the database. Nothing reads `data/evals/`, so the agent can't see the answer key.
- Claim states: `waiting`, `in_progress`, `awaiting_sign_off`, `decided`. The seed's `open` becomes `waiting`.
- The $1,000 limit lives in the backend, not the prompt. The pay operation refuses an amount over the limit until a handler signs off, so the agent can't get round it.
- The agent's instructions are a file in the backend, served by the API: the agent fetches them and the dashboard shows them read only.
- The agent streams its steps (tool calls, results, final reply) to the backend as it works. The dashboard polls every 2 seconds. Polling is simpler than websockets and fine for three handlers.
- No sign-in, so sign-off means picking a handler from `handlers.json`. The agent sees a customer's claim history, not their address or date of birth.

## Phase 1: Backend data and read API
Builds the database, the seeding and the read-only operations the agent and dashboard need.
- [x] `GET /api/claims` lists all 25 claims in queue order, each with its state
- [x] `GET /api/claims/CLM-1001` returns the claim with its policy, plan limits, add-ons and the customer's claim history
- [x] `GET /api/policy-wording`, `GET /api/instructions` and `GET /api/handlers` return their content
- [x] Each operation has an `operation_id`, a one-line docstring and no optional inputs (checked by a test over the OpenAPI schema)
- [x] A test shows no file under `data/evals/` is read
- [x] `npm run check:python` passes with 80%+ coverage

## Phase 2: Backend workflow and the payment rule
Adds the operations that move a claim through its states.
- [x] Start moves a claim to `in_progress`; steps can be added and listed in order
- [x] Recording a decision takes the decision, payout, two-or-three-sentence reason and policy section
- [x] Paying $1,000 or less on an approved claim records the payment and the claim is `decided`
- [x] An approval over $1,000 goes to `awaiting_sign_off`; paying it returns 403 and records nothing
- [x] A handler's sign-off releases the payment and the claim is `decided`
- [x] Paying twice, paying a declined claim or paying a different amount from the payout is refused
- [x] A curl session through the whole flow on a fresh database shows each response above

## Phase 3: The UnderCover Agent
Replaces the hello-world agent with one that decides claims.
- [x] Tools: get the claim, get the policy wording, record the decision, pay the claim, all through the API
- [x] `run(claim_id, thread_id)` fetches its instructions from the backend and posts each step as it goes
- [x] `uv run -m agent` works every waiting claim in queue order; `uv run -m agent CLM-1001` works one
- [x] Stub-model tests cover an approval paid in full, a decline, and an over-limit approval whose payment is blocked
- [x] A live run on CLM-1001 (about a cent with GPT-6 Luna) decides it with a reason and a policy section. Run with `MODEL_NAME=openrouter/free`, as the OpenRouter account has no credits: approved, $420 paid, section 3

## Phase 4: Dashboard queue, claim and instructions
Builds the three screens in the brand's fonts, colors and light and dark modes.
- [x] Queue: each claim's id, customer, type, amount and a colored state badge, filterable by state
- [x] Claim: story, items, documents, policy and history, then the decision, payout, reason and section
- [x] Instructions: the agent's instructions, read only
- [x] Vitest covers each screen; `npm run check:ts` passes with 80%+ coverage

## Phase 5: Live steps and sign-off
- [x] While a claim is in progress its page shows the steps as they arrive, without a reload
- [x] A claim awaiting sign-off shows a handler picker and a Sign off button; signing off shows the payment
- [x] Playwright tests drive the flow through the API on a fresh database, with no model
- [x] `npm run e2e` passes

## Phase 6: The pilot end to end
- [x] Run the agent over the queue with the backend and dashboard up. On `openrouter/free`, stopped after CLM-1003 to save the free daily allowance: CLM-1001 and CLM-1002 approved and paid, CLM-1003 approved at $1,350 and held for sign-off
- [x] With the Playwright MCP server, watch steps appear live, sign off a claim over $1,000 and take screenshots in both modes
- [x] `docs/STATUS.md` gives the commands and what's built; `npm run check` passes
