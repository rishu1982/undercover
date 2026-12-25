import threading

import pytest
from fastapi.testclient import TestClient

from backend import runner
from backend.main import app

client = TestClient(app)


def decide(claim_id, decision="decline", payout=0):
    client.post(f"/api/claims/{claim_id}/start")
    client.post(
        f"/api/claims/{claim_id}/decision",
        json={
            "decision": decision,
            "payout": payout,
            "reason": "Checked against the wording.",
            "policy_section": "9. General exclusions",
        },
    )


def claim(claim_id):
    return client.get(f"/api/claims/{claim_id}").json()


@pytest.fixture
def worked(monkeypatch):
    """Replace the agent with one that declines each claim and records the order."""
    order: list[str] = []

    def fake_run(claim_id, thread_id):
        order.append(claim_id)
        decide(claim_id)

    monkeypatch.setattr(runner, "run", fake_run)
    yield order
    runner.worker.wait()


@pytest.fixture
def gate(monkeypatch):
    """Replace the agent with one that waits until the test opens the gate."""
    opened = threading.Event()
    monkeypatch.setattr(runner, "run", lambda claim_id, thread_id: opened.wait(5))
    yield opened
    opened.set()
    runner.worker.wait()


def test_process_one_claim(worked):
    assert client.post("/api/claims/CLM-1004/process").json() == {
        "queued": ["CLM-1004"]
    }
    runner.worker.wait()
    assert worked == ["CLM-1004"]
    assert claim("CLM-1004")["status"] == "decided"
    assert client.get("/api/queue").json() == {"queued": []}


def test_process_the_queue_in_order(worked):
    decide("CLM-1001")
    queued = client.post("/api/queue/process").json()["queued"]
    assert len(queued) == 24
    assert queued[0] == "CLM-1002"
    runner.worker.wait()
    assert worked == queued
    statuses = {c["status"] for c in client.get("/api/claims").json()}
    assert statuses == {"decided"}


def test_a_claim_is_queued_while_the_agent_works(gate):
    client.post("/api/claims/CLM-1004/process")
    assert client.get("/api/queue").json() == {"queued": ["CLM-1004"]}
    again = client.post("/api/claims/CLM-1004/process")
    assert again.status_code == 409
    assert again.json() == {"detail": "Claim CLM-1004 is already queued."}
    assert client.post("/api/claims/CLM-1004/reset").status_code == 409
    reset_all = client.post("/api/queue/reset")
    assert reset_all.status_code == 409
    assert reset_all.json()["detail"].startswith("The agent is still working")


def test_only_waiting_claims_are_processed(worked):
    decide("CLM-1001")
    refused = client.post("/api/claims/CLM-1001/process")
    assert refused.status_code == 409
    assert refused.json() == {"detail": "Claim CLM-1001 is decided, not waiting."}
    runner.work("CLM-1001")
    assert worked == []


def test_a_failed_run_puts_the_claim_back_with_the_reason(monkeypatch):
    def failing_run(claim_id, thread_id):
        decide(claim_id, "approve", 420)
        raise RuntimeError("Insufficient credits")

    monkeypatch.setattr(runner, "run", failing_run)
    client.post("/api/claims/CLM-1001/process")
    runner.worker.wait()
    failed = claim("CLM-1001")
    assert failed["status"] == "waiting"
    assert failed["decision"] is None
    last = client.get("/api/claims/CLM-1001/steps").json()[-1]
    assert last["kind"] == "error"
    assert last["content"] == "The agent stopped: Insufficient credits"


def test_a_failure_after_the_decision_keeps_it(monkeypatch):
    def late_failure(claim_id, thread_id):
        decide(claim_id)
        raise RuntimeError("Lost connection")

    monkeypatch.setattr(runner, "run", late_failure)
    runner.work("CLM-1002")
    assert claim("CLM-1002")["status"] == "decided"
    assert claim("CLM-1002")["decision"]["decision"] == "decline"


def test_reset_one_claim():
    decide("CLM-1001", "approve", 420)
    client.post("/api/claims/CLM-1001/pay", json={"amount": 420})
    assert client.post("/api/claims/CLM-1001/reset").json() == {
        "claim_id": "CLM-1001",
        "status": "waiting",
    }
    reset = claim("CLM-1001")
    assert reset["status"] == "waiting"
    assert reset["decision"] is None
    assert reset["payment"] is None
    assert client.get("/api/claims/CLM-1001/steps").json() == []


def test_a_claim_in_progress_cannot_be_reset():
    client.post("/api/claims/CLM-1001/start")
    refused = client.post("/api/claims/CLM-1001/reset")
    assert refused.status_code == 409
    assert refused.json() == {"detail": "The agent is working on claim CLM-1001."}


def test_reset_every_claim():
    decide("CLM-1001")
    decide("CLM-1003", "approve", 2900)
    client.post("/api/claims/CLM-1004/start")
    assert client.post("/api/queue/reset").json() == {"reset": 25}
    claims = client.get("/api/claims").json()
    assert {c["status"] for c in claims} == {"waiting"}
    assert {c["decision"] for c in claims} == {None}
    assert client.get("/api/claims/CLM-1004/steps").json() == []
