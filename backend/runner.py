"""Work claims with the UnderCover Agent in the background, for the dashboard."""

import threading
import uuid
from contextlib import closing
from datetime import UTC, datetime

from agent.main import run
from backend import db


def stop(claim_id: str, reason: str) -> None:
    """Record why a run failed; a claim left mid-run goes back to waiting."""
    with closing(db.connect()) as conn, conn:
        conn.execute(
            "INSERT INTO steps (claim_id, kind, content, created_at) "
            "VALUES (?, 'error', ?, ?)",
            (claim_id, reason, datetime.now(UTC).isoformat(timespec="seconds")),
        )
        status = conn.execute(
            "SELECT status FROM claims WHERE claim_id = ?", (claim_id,)
        ).fetchone()["status"]
        if status == "in_progress":
            conn.execute("DELETE FROM decisions WHERE claim_id = ?", (claim_id,))
            conn.execute(
                "UPDATE claims SET status = 'waiting' WHERE claim_id = ?", (claim_id,)
            )


def work(claim_id: str) -> None:
    """Run the agent on a claim still waiting, recording any failure on the claim.

    Any error is caught: in the background, no one is watching a terminal.
    """
    with closing(db.connect()) as conn:
        status = conn.execute(
            "SELECT status FROM claims WHERE claim_id = ?", (claim_id,)
        ).fetchone()["status"]
    if status != "waiting":
        return
    try:
        run(claim_id, str(uuid.uuid4()))
    except Exception as error:
        stop(claim_id, f"The agent stopped: {error}")


class Worker:
    """Works the claims the dashboard queues, one at a time, on a background thread."""

    def __init__(self) -> None:
        self.queued: list[str] = []
        self.lock = threading.Lock()
        self.thread: threading.Thread | None = None

    def add(self, claim_ids: list[str]) -> list[str]:
        """Queue the claims not already queued, starting the thread if it is idle."""
        with self.lock:
            added = [c for c in claim_ids if c not in self.queued]
            self.queued.extend(added)
            if added and self.thread is None:
                self.thread = threading.Thread(target=self.drain, daemon=True)
                self.thread.start()
        return added

    def drain(self) -> None:
        """Work through the queue in order until it is empty."""
        while True:
            with self.lock:
                if not self.queued:
                    self.thread = None
                    return
                claim_id = self.queued[0]
            work(claim_id)
            with self.lock:
                self.queued.remove(claim_id)

    def wait(self) -> None:
        """Block until the queue is empty."""
        thread = self.thread
        if thread:
            thread.join()


worker = Worker()
