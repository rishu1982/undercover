# Status

The claims pilot is built: every phase of `docs/PLAN.md` is done. Since then, the dashboard can start the agent and reset claims.

## What's built

- `backend/`: FastAPI on SQLite. The database (`undercover.db`, gitignored) is created from `data/` by `backend/seed.py` the first time the backend starts; `data/evals/` is never read. It serves the queue, a claim in full with its policy, plan and the customer's claim history (not their contact details), the policy wording, the agent's instructions (`backend/instructions.md`) and the handlers. It runs the claim workflow: start a claim, record the agent's steps, record a decision, pay, and a handler's sign-off. A claim is `waiting`, `in_progress`, `awaiting_sign_off` or `decided`. The pay operation refuses a payout over $1,000 (the limit in `data/company.json`) with a 403; a handler's sign-off releases that payment. It also runs the agent for the dashboard: `backend/runner.py` keeps a queue in memory and works it one claim at a time on a background thread. Process queues one waiting claim, Process all every waiting claim in queue order, and `GET /api/queue` lists what's queued. If a run fails, the reason is recorded as a step and a claim left mid-run goes back to waiting. Reset clears one claim's decision, payment and steps; Reset all does it for every claim. Neither works on a claim the agent is working on.
- `agent/`: the UnderCover Agent, LangChain's `create_agent` on OpenRouter. `run(claim_id, thread_id)` starts the claim, fetches its instructions from the backend and works the claim with four tools, each bound to that claim: get the claim, get the policy wording, record the decision, pay. Each tool call, result and reply is posted to the backend as a step. It reaches the data only through the backend's API. A model call that takes more than 120 seconds fails, so a hung call can't block the queue.
- `dashboard/`: React, Vite and TypeScript in the brand's fonts and colors, in light and dark mode. The queue, with a badge for each state, a filter by state, Process all and Reset all buttons, and a button on each claim: Process when it's waiting, Queued when it's waiting its turn, Working while the agent is on it, and Reset once it's decided or waiting for sign-off; a claim in full, with the decision, payout, reason, policy section, payment, the agent's steps as it takes them, and a handler picker and Sign off button when a payout waits for sign-off; and the agent's instructions, read only. Screens poll the backend every 2 seconds.
- `e2e/`: Playwright tests of the queue, the instructions, a decided claim, live steps, the sign-off, Reset and Reset all, and that Process and Process all reach the backend (those two answered by the test, so no model runs). They drive the flow through the API with no model, one test at a time, on their own ports (backend 8001, dashboard 5174) and a fresh database in the system's temp folder, so they never touch the dev data.

## Commands

- `npm run dev`: start the backend on port 8000 and the dashboard on http://localhost:5173. The backend reloads when `backend/` or `agent/` changes; a reload drops the agent's queue and stops a run mid-claim
- In the dashboard: Process or Process all to run the agent, Reset or Reset all to put claims back to waiting
- `uv run -m agent`: work every waiting claim in queue order (with the backend running)
- `uv run -m agent CLM-1001`: work one claim; a claim left in progress by a failed or stopped run can be run again this way
- `npm run reset` (or `uv run -m backend.seed`): recreate the database from `data/`, with every claim back to waiting and no decisions, payments or steps
- `npm run check`: run every check

The agent uses `openai/gpt-6-luna` at low reasoning effort, or the model in `MODEL_NAME`, such as `MODEL_NAME=openrouter/free uv run -m agent`. For the dashboard's runs, set `MODEL_NAME` in `.env` or in the shell that starts `npm run dev`.

## Known limits

- The agent works from the policy wording alone, as the spec asks; the claims manual is not used yet.
- On the free model the agent makes mistakes on harder claims. In a trial run it applied the $300 per-item limit for belongings to a medical bill on CLM-1003. The steps on the claim's page show its working, and payouts over $1,000 wait for a handler.
- No evaluation against the handlers' decisions yet.
- The dashboard's queue lives in the backend's memory. A restart or reload drops it, and a run stopped mid-claim leaves the claim in progress, with no button; Reset all clears it, or `uv run -m agent CLM-xxxx` runs it again.
