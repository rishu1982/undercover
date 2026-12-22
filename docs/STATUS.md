# Status

The claims pilot, built phase by phase from `docs/PLAN.md`.

## Built so far

- `backend/`: FastAPI on SQLite. The database (`undercover.db`, gitignored) is created from `data/` the first time the backend starts; `data/evals/` is never read. Read operations: the queue, a claim in full with its policy, plan and the customer's claim history, the policy wording, the agent's instructions (`backend/instructions.md`) and the handlers.
- `agent/`: still the hello-world agent.
- `dashboard/`: still one page that shows whether the backend is up.

## Commands

- `npm run dev`: start the backend on port 8000 and the dashboard on port 5173
- `npm run reset`: recreate the database from `data/`
- `npm run check`: run every check
