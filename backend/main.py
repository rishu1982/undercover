"""The UnderCover backend."""

import json
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

from backend import db, seed
from backend.runner import worker

INSTRUCTIONS = Path(__file__).parent / "instructions.md"


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Create the database from data/ the first time the backend starts."""
    if not db.path().exists():
        seed.reset()
    yield


app = FastAPI(title="UnderCover", lifespan=lifespan)

Db = Annotated[sqlite3.Connection, Depends(db.session)]


def find(conn: sqlite3.Connection, table: str, key: str, value: str) -> dict[str, Any]:
    """Return one record by its key."""
    row = conn.execute(
        f"SELECT record FROM {table} WHERE {key} = ?",  # noqa: S608
        (value,),
    ).fetchone()
    return json.loads(row["record"])


def document(conn: sqlite3.Connection, name: str) -> str:
    """Return one of the stored documents."""
    return conn.execute(
        "SELECT content FROM documents WHERE name = ?", (name,)
    ).fetchone()["content"]


def claim_row(conn: sqlite3.Connection, claim_id: str) -> sqlite3.Row:
    """Return a claim's row, or a 404 if there is no such claim."""
    row = conn.execute(
        "SELECT * FROM claims WHERE claim_id = ?", (claim_id,)
    ).fetchone()
    if row is None:
        raise HTTPException(404, f"There is no claim {claim_id}.")
    return row


def optional_row(
    conn: sqlite3.Connection, table: str, claim_id: str
) -> dict[str, Any] | None:
    """Return a claim's decision or payment, if it has one."""
    row = conn.execute(
        f"SELECT * FROM {table} WHERE claim_id = ?",  # noqa: S608
        (claim_id,),
    ).fetchone()
    return dict(row) if row else None


@app.get("/api/health", operation_id="health")
def health() -> dict[str, str]:
    """Check that the backend is running."""
    return {"status": "ok"}


@app.get("/api/claims", operation_id="list_claims")
def list_claims(conn: Db) -> list[dict[str, Any]]:
    """List the claims queue in order, with where each claim stands."""
    rows = conn.execute(
        """
        SELECT c.claim_id, c.status, c.record, d.decision, d.payout,
               json_extract(cu.record, '$.name') AS customer_name
        FROM claims c
        JOIN customers cu ON cu.customer_id = json_extract(c.record, '$.customer_id')
        LEFT JOIN decisions d ON d.claim_id = c.claim_id
        ORDER BY c.rowid
        """
    ).fetchall()
    claims = []
    for row in rows:
        record = json.loads(row["record"])
        claims.append(
            {
                "claim_id": row["claim_id"],
                "status": row["status"],
                "customer_name": row["customer_name"],
                "claim_type": record["claim_type"],
                "summary": record["summary"],
                "amount_claimed": record["amount_claimed"],
                "submitted_on": record["submitted_on"],
                "decision": row["decision"],
                "payout": row["payout"],
            }
        )
    return claims


@app.get("/api/claims/{claim_id}", operation_id="get_claim")
def get_claim(claim_id: str, conn: Db) -> dict[str, Any]:
    """Get a claim in full, with its policy, plan and the customer's claim history."""
    row = claim_row(conn, claim_id)
    claim = json.loads(row["record"])
    policy = find(conn, "policies", "policy_id", claim["policy_id"])
    customer = find(conn, "customers", "customer_id", claim["customer_id"])
    return {
        **claim,
        "status": row["status"],
        "policy": policy,
        "plan": find(conn, "plans", "plan", policy["plan"]),
        "add_ons": [find(conn, "add_ons", "add_on", a) for a in policy["add_ons"]],
        "deductible_applies_to": json.loads(document(conn, "deductible_applies_to")),
        "customer": {
            "customer_id": customer["customer_id"],
            "name": customer["name"],
            "customer_since": customer["customer_since"],
            "previous_claims": customer["previous_claims"],
        },
        "decision": optional_row(conn, "decisions", claim_id),
        "payment": optional_row(conn, "payments", claim_id),
    }


@app.get("/api/policy-wording", operation_id="get_policy_wording")
def get_policy_wording(conn: Db) -> dict[str, str]:
    """Get the policy wording that decisions follow."""
    return {"text": document(conn, "policy_wording")}


@app.get("/api/instructions", operation_id="get_instructions")
def get_instructions() -> dict[str, str]:
    """Get the UnderCover Agent's instructions."""
    return {"text": INSTRUCTIONS.read_text(encoding="utf-8")}


@app.get("/api/handlers", operation_id="list_handlers")
def list_handlers(conn: Db) -> list[dict[str, Any]]:
    """List the claims handlers who can sign off payouts."""
    rows = conn.execute("SELECT record FROM handlers ORDER BY handler_id").fetchall()
    return [json.loads(row["record"]) for row in rows]


class Step(BaseModel):
    kind: Literal["tool_call", "tool_result", "reply", "error"]
    content: str


class Decision(BaseModel):
    decision: Literal["approve", "decline", "refer"]
    payout: float = Field(ge=0)
    reason: str
    policy_section: str


class Payment(BaseModel):
    amount: float = Field(gt=0)


class SignOff(BaseModel):
    handler_id: str


def now() -> str:
    """Return the time now in UTC, to the second."""
    return datetime.now(UTC).isoformat(timespec="seconds")


def money(amount: float) -> str:
    """Format an amount in US dollars, such as $1,250.00."""
    return f"${amount:,.2f}"


def approval_limit(conn: sqlite3.Connection) -> float:
    """Return the largest payout the agent can pay without a handler's sign-off."""
    return json.loads(document(conn, "company"))["payout_approval_limit"]


def set_status(conn: sqlite3.Connection, claim_id: str, status: str) -> None:
    """Move a claim to a new state."""
    conn.execute("UPDATE claims SET status = ? WHERE claim_id = ?", (status, claim_id))


def pay(
    conn: sqlite3.Connection, claim_id: str, amount: float, signed_off_by: str | None
) -> dict[str, Any]:
    """Record a payment and mark the claim decided."""
    payment = {
        "claim_id": claim_id,
        "amount": amount,
        "signed_off_by": signed_off_by,
        "paid_at": now(),
    }
    conn.execute(
        "INSERT INTO payments VALUES (:claim_id, :amount, :signed_off_by, :paid_at)",
        payment,
    )
    set_status(conn, claim_id, "decided")
    return payment


@app.post("/api/claims/{claim_id}/start", operation_id="start_claim")
def start_claim(claim_id: str, conn: Db) -> dict[str, str]:
    """Mark a claim in progress, clearing anything left from an earlier run."""
    status = claim_row(conn, claim_id)["status"]
    if status not in {"waiting", "in_progress"}:
        raise HTTPException(409, f"Claim {claim_id} is {status} and can't be started.")
    conn.execute("DELETE FROM steps WHERE claim_id = ?", (claim_id,))
    conn.execute("DELETE FROM decisions WHERE claim_id = ?", (claim_id,))
    set_status(conn, claim_id, "in_progress")
    return {"claim_id": claim_id, "status": "in_progress"}


@app.post("/api/claims/{claim_id}/steps", operation_id="add_step")
def add_step(claim_id: str, step: Step, conn: Db) -> dict[str, Any]:
    """Record one step the agent took on a claim."""
    claim_row(conn, claim_id)
    cursor = conn.execute(
        "INSERT INTO steps (claim_id, kind, content, created_at) VALUES (?, ?, ?, ?)",
        (claim_id, step.kind, step.content, now()),
    )
    return {"step_id": cursor.lastrowid, **step.model_dump()}


@app.get("/api/claims/{claim_id}/steps", operation_id="list_steps")
def list_steps(claim_id: str, conn: Db) -> list[dict[str, Any]]:
    """List the steps the agent has taken on a claim, oldest first."""
    claim_row(conn, claim_id)
    rows = conn.execute(
        "SELECT * FROM steps WHERE claim_id = ? ORDER BY step_id", (claim_id,)
    ).fetchall()
    return [dict(row) for row in rows]


@app.post("/api/claims/{claim_id}/decision", operation_id="record_decision")
def record_decision(claim_id: str, decision: Decision, conn: Db) -> dict[str, Any]:
    """Record the decision on a claim, with its payout, reason and policy section."""
    if claim_row(conn, claim_id)["status"] != "in_progress":
        raise HTTPException(409, f"Claim {claim_id} is not in progress.")
    if optional_row(conn, "decisions", claim_id):
        raise HTTPException(409, f"Claim {claim_id} already has a decision.")
    approved = decision.decision == "approve"
    if approved and decision.payout == 0:
        raise HTTPException(422, "An approval needs a payout above $0.00.")
    if not approved and decision.payout != 0:
        raise HTTPException(422, "Only an approval has a payout; use 0.")
    conn.execute(
        "INSERT INTO decisions VALUES (?, ?, ?, ?, ?, ?)",
        (
            claim_id,
            decision.decision,
            round(decision.payout, 2),
            decision.reason,
            decision.policy_section,
            now(),
        ),
    )
    if not approved:
        status = "decided"
    elif decision.payout > approval_limit(conn):
        status = "awaiting_sign_off"
    else:
        status = "in_progress"
    set_status(conn, claim_id, status)
    return {**decision.model_dump(), "status": status}


@app.post("/api/claims/{claim_id}/pay", operation_id="pay_claim")
def pay_claim(claim_id: str, payment: Payment, conn: Db) -> dict[str, Any]:
    """Pay the approved payout on a claim; over the limit it needs a sign-off first."""
    claim_row(conn, claim_id)
    decision = optional_row(conn, "decisions", claim_id)
    if decision is None or decision["decision"] != "approve":
        raise HTTPException(409, f"Claim {claim_id} has no approval to pay.")
    if optional_row(conn, "payments", claim_id):
        raise HTTPException(409, f"Claim {claim_id} is already paid.")
    if round(payment.amount, 2) != decision["payout"]:
        raise HTTPException(
            409,
            f"The payment must be the approved payout, {money(decision['payout'])}.",
        )
    limit = approval_limit(conn)
    if payment.amount > limit:
        raise HTTPException(
            403,
            f"A payout over {money(limit)} needs a handler's sign-off. "
            "The payment waits until a handler signs off.",
        )
    return pay(conn, claim_id, decision["payout"], None)


@app.post("/api/claims/{claim_id}/sign-off", operation_id="sign_off_claim")
def sign_off_claim(claim_id: str, sign_off: SignOff, conn: Db) -> dict[str, Any]:
    """Sign off a claim's payout as a handler, which releases the payment."""
    if claim_row(conn, claim_id)["status"] != "awaiting_sign_off":
        raise HTTPException(409, f"Claim {claim_id} is not waiting for sign-off.")
    row = conn.execute(
        "SELECT record FROM handlers WHERE handler_id = ?", (sign_off.handler_id,)
    ).fetchone()
    if row is None:
        raise HTTPException(404, f"There is no handler {sign_off.handler_id}.")
    if not json.loads(row["record"])["can_approve_over_limit"]:
        raise HTTPException(403, f"{sign_off.handler_id} can't sign off payouts.")
    payout = conn.execute(
        "SELECT payout FROM decisions WHERE claim_id = ?", (claim_id,)
    ).fetchone()["payout"]
    return pay(conn, claim_id, payout, sign_off.handler_id)


def clear(conn: sqlite3.Connection, claim_id: str) -> None:
    """Remove a claim's decision, payment and steps and put it back to waiting."""
    for table in ("decisions", "payments", "steps"):
        conn.execute(
            f"DELETE FROM {table} WHERE claim_id = ?",  # noqa: S608
            (claim_id,),
        )
    set_status(conn, claim_id, "waiting")


@app.get("/api/queue", operation_id="get_queue")
def get_queue() -> dict[str, list[str]]:
    """List the claims queued for the agent from the dashboard, in order."""
    return {"queued": list(worker.queued)}


@app.post("/api/claims/{claim_id}/process", operation_id="process_claim")
def process_claim(claim_id: str, conn: Db) -> dict[str, list[str]]:
    """Queue a waiting claim for the agent, which works it in the background."""
    status = claim_row(conn, claim_id)["status"]
    if status != "waiting":
        raise HTTPException(409, f"Claim {claim_id} is {status}, not waiting.")
    if claim_id in worker.queued:
        raise HTTPException(409, f"Claim {claim_id} is already queued.")
    return {"queued": worker.add([claim_id])}


@app.post("/api/queue/process", operation_id="process_queue")
def process_queue(conn: Db) -> dict[str, list[str]]:
    """Queue every waiting claim for the agent, in queue order."""
    rows = conn.execute(
        "SELECT claim_id FROM claims WHERE status = 'waiting' ORDER BY rowid"
    ).fetchall()
    return {"queued": worker.add([row["claim_id"] for row in rows])}


@app.post("/api/claims/{claim_id}/reset", operation_id="reset_claim")
def reset_claim(claim_id: str, conn: Db) -> dict[str, str]:
    """Put a claim back to waiting, clearing its decision, payment and steps."""
    if claim_row(conn, claim_id)["status"] == "in_progress" or (
        claim_id in worker.queued
    ):
        raise HTTPException(409, f"The agent is working on claim {claim_id}.")
    clear(conn, claim_id)
    return {"claim_id": claim_id, "status": "waiting"}


@app.post("/api/queue/reset", operation_id="reset_queue")
def reset_queue(conn: Db) -> dict[str, int]:
    """Put every claim back to waiting, clearing all decisions, payments and steps."""
    if worker.queued:
        raise HTTPException(
            409, "The agent is still working through the queue. Reset when it's done."
        )
    rows = conn.execute("SELECT claim_id FROM claims").fetchall()
    for row in rows:
        clear(conn, row["claim_id"])
    return {"reset": len(rows)}
