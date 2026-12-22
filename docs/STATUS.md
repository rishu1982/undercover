# Status

The claims pilot, built phase by phase from `docs/PLAN.md`.

## Built so far

- `backend/`: FastAPI on SQLite. The database (`undercover.db`, gitignored) is created from `data/` the first time the backend starts; `data/evals/` is never read. Read operations: the queue, a claim in full with its policy, plan and the customer's claim history, the policy wording, the agent's instructions (`backend/instructions.md`) and the handlers.
- The claim workflow: start a claim, record the agent's steps, record a decision, pay, and a handler's sign-off. A claim is `waiting`, `in_progress`, `awaiting_sign_off` or `decided`. The pay operation refuses a payout over $1,000 (the limit in `data/company.json`) with a 403; a handler's sign-off releases that payment.
- `agent/`: the UnderCover Agent, LangChain's `create_agent` on OpenRouter. `run(claim_id, thread_id)` starts the claim, fetches its instructions from the backend and works the claim with four tools, each bound to that claim: get the claim, get the policy wording, record the decision, pay. Each tool call, result and reply is posted to the backend as a step. It works through the backend's API only; a payout over $1,000 is refused by the backend until a handler signs off.
- `dashboard/`: React, Vite and TypeScript in the brand's fonts and colors, in light and dark mode. Three screens: the queue (with a colored badge for each state and a filter by state), a claim in full (decision, payout, reason, policy section, payment, story, items, documents, policy and the customer's earlier claims) and the agent's instructions, read only. Screens poll the backend every 2 seconds, so a claim's page shows the agent's steps as it takes them. A claim waiting for sign-off has a handler picker and a Sign off button, which releases the payment.
- `e2e/`: Playwright tests of the queue, the instructions, a decided claim, live steps and the sign-off. They drive the flow through the API with no model, on their own ports (backend 8001, dashboard 5174) and a fresh database in the system's temp folder, so they never touch the dev data.

## Commands

- `npm run dev`: start the backend on port 8000 and the dashboard on port 5173
- `npm run reset`: recreate the database from `data/`
- `npm run check`: run every check
- `uv run -m agent`: work every waiting claim in queue order (the backend must be running)
- `uv run -m agent CLM-1001`: work one claim; a claim left in progress by a failed run can be run again this way
- The agent uses `openai/gpt-6-luna` at low reasoning effort, or the model in `MODEL_NAME`, such as `MODEL_NAME=openrouter/free`
