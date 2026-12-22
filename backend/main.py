"""The UnderCover backend."""

import json
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException

from backend import db

INSTRUCTIONS = Path(__file__).parent / "instructions.md"


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Create the database from data/ the first time the backend starts."""
    if not db.path().exists():
        db.reset()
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
