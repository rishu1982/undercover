"""The UnderCover database: SQLite, seeded from the business records in data/."""

import json
import os
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any

DATA = Path(__file__).parent.parent / "data"

SCHEMA = """
CREATE TABLE claims (
    claim_id TEXT PRIMARY KEY, status TEXT NOT NULL, record TEXT NOT NULL
);
CREATE TABLE policies (policy_id TEXT PRIMARY KEY, record TEXT NOT NULL);
CREATE TABLE customers (customer_id TEXT PRIMARY KEY, record TEXT NOT NULL);
CREATE TABLE plans (plan TEXT PRIMARY KEY, record TEXT NOT NULL);
CREATE TABLE add_ons (add_on TEXT PRIMARY KEY, record TEXT NOT NULL);
CREATE TABLE handlers (handler_id TEXT PRIMARY KEY, record TEXT NOT NULL);
CREATE TABLE documents (name TEXT PRIMARY KEY, content TEXT NOT NULL);
CREATE TABLE decisions (
    claim_id TEXT PRIMARY KEY,
    decision TEXT NOT NULL,
    payout REAL NOT NULL,
    reason TEXT NOT NULL,
    policy_section TEXT NOT NULL,
    decided_at TEXT NOT NULL
);
CREATE TABLE payments (
    claim_id TEXT PRIMARY KEY,
    amount REAL NOT NULL,
    signed_off_by TEXT,
    paid_at TEXT NOT NULL
);
CREATE TABLE steps (
    step_id INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def path() -> Path:
    """Return the database file, from UNDERCOVER_DB or undercover.db by default."""
    return Path(os.getenv("UNDERCOVER_DB", "undercover.db"))


def connect() -> sqlite3.Connection:
    """Open the database with rows that read like dicts."""
    db = sqlite3.connect(path(), check_same_thread=False)
    db.row_factory = sqlite3.Row
    return db


def session() -> Iterator[sqlite3.Connection]:
    """Give one request a connection, committing its changes at the end."""
    db = connect()
    try:
        with db:
            yield db
    finally:
        db.close()


def load(name: str) -> Any:
    """Read one of the JSON files in data/."""
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def reset() -> None:
    """Create the database afresh from data/, leaving out data/evals/."""
    path().unlink(missing_ok=True)
    plans = load("plans.json")
    company = load("company.json")
    tables: dict[str, tuple[str, list[dict[str, Any]]]] = {
        "policies": ("policy_id", load("policies.json")),
        "customers": ("customer_id", load("customers.json")),
        "plans": ("plan", plans["plans"]),
        "add_ons": ("add_on", plans["add_ons"]),
        "handlers": ("handler_id", load("handlers.json")),
    }
    db = connect()
    with db:
        db.executescript(SCHEMA)
        for table, (key, records) in tables.items():
            db.executemany(
                f"INSERT INTO {table} ({key}, record) VALUES (?, ?)",  # noqa: S608
                [(record[key], json.dumps(record)) for record in records],
            )
        db.executemany(
            "INSERT INTO claims (claim_id, status, record) VALUES (?, 'waiting', ?)",
            [
                (
                    c["claim_id"],
                    json.dumps({k: v for k, v in c.items() if k != "status"}),
                )
                for c in load("claims.json")
            ],
        )
        wording = (DATA / "policy_wording.md").read_text(encoding="utf-8")
        db.executemany(
            "INSERT INTO documents (name, content) VALUES (?, ?)",
            [
                ("company", json.dumps(company)),
                ("deductible_applies_to", json.dumps(plans["deductible_applies_to"])),
                ("policy_wording", wording),
            ],
        )
    db.close()


if __name__ == "__main__":
    reset()
    print(f"Created {path()} from data/")
