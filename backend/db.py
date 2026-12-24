"""The UnderCover database: where it lives and how requests connect to it."""

import os
import sqlite3
from collections.abc import Iterator
from pathlib import Path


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
