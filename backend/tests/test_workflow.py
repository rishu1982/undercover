import json

from fastapi.testclient import TestClient

from backend import db
from backend.main import app

client = TestClient(app)

REASON = "The flight was canceled. Section 3 covers the costs."


def decide(claim_id, decision, payout):
    return client.post(
        f"/api/claims/{claim_id}/decision",
        json={
            "decision": decision,
            "payout": payout,
            "reason": REASON,
            "policy_section": "3. Trip Delay",
        },
    )


def status(claim_id):
    return client.get(f"/api/claims/{claim_id}").json()["status"]


def test_start_and_record_steps():
    assert client.post("/api/claims/CLM-1001/start").json() == {
        "claim_id": "CLM-1001",
        "status": "in_progress",
    }
    client.post(
        "/api/claims/CLM-1001/steps", json={"kind": "tool_call", "content": "a"}
    )
    client.post("/api/claims/CLM-1001/steps", json={"kind": "reply", "content": "b"})
    steps = client.get("/api/claims/CLM-1001/steps").json()
    assert [(s["kind"], s["content"]) for s in steps] == [
        ("tool_call", "a"),
        ("reply", "b"),
    ]


def test_restart_clears_an_earlier_run():
    client.post("/api/claims/CLM-1001/start")
    client.post("/api/claims/CLM-1001/steps", json={"kind": "reply", "content": "a"})
    decide("CLM-1001", "approve", 420)
    client.post("/api/claims/CLM-1001/start")
    assert client.get("/api/claims/CLM-1001/steps").json() == []
    assert client.get("/api/claims/CLM-1001").json()["decision"] is None


def test_approve_and_pay_within_the_limit():
    client.post("/api/claims/CLM-1001/start")
    assert decide("CLM-1001", "approve", 420).json()["status"] == "in_progress"
    payment = client.post("/api/claims/CLM-1001/pay", json={"amount": 420}).json()
    assert payment["amount"] == 420
    assert payment["signed_off_by"] is None
    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["status"] == "decided"
    assert claim["decision"]["reason"] == REASON
    assert claim["payment"]["amount"] == 420
    assert client.get("/api/claims").json()[0]["payout"] == 420


def test_payment_over_the_limit_is_blocked_until_sign_off():
    client.post("/api/claims/CLM-1003/start")
    assert decide("CLM-1003", "approve", 1250).json()["status"] == "awaiting_sign_off"
    response = client.post("/api/claims/CLM-1003/pay", json={"amount": 1250})
    assert response.status_code == 403
    assert "sign-off" in response.json()["detail"]
    assert client.get("/api/claims/CLM-1003").json()["payment"] is None

    payment = client.post(
        "/api/claims/CLM-1003/sign-off", json={"handler_id": "HND-01"}
    ).json()
    assert payment["amount"] == 1250
    assert payment["signed_off_by"] == "HND-01"
    assert status("CLM-1003") == "decided"
    again = client.post("/api/claims/CLM-1003/pay", json={"amount": 1250})
    assert again.status_code == 409


def test_decline_and_refer_are_decided_without_payment():
    for claim_id, decision in [("CLM-1001", "decline"), ("CLM-1002", "refer")]:
        client.post(f"/api/claims/{claim_id}/start")
        assert decide(claim_id, decision, 0).json()["status"] == "decided"
        response = client.post(f"/api/claims/{claim_id}/pay", json={"amount": 10})
        assert response.status_code == 409


def test_payment_must_match_the_payout():
    client.post("/api/claims/CLM-1001/start")
    decide("CLM-1001", "approve", 420)
    response = client.post("/api/claims/CLM-1001/pay", json={"amount": 400})
    assert response.status_code == 409
    assert response.json()["detail"] == (
        "The payment must be the approved payout, $420.00."
    )
    assert client.post("/api/claims/CLM-1001/pay", json={"amount": 420}).is_success
    assert (
        client.post("/api/claims/CLM-1001/pay", json={"amount": 420}).status_code == 409
    )


def test_decision_rules():
    assert decide("CLM-1001", "approve", 420).status_code == 409
    client.post("/api/claims/CLM-1001/start")
    assert decide("CLM-1001", "approve", 0).status_code == 422
    assert decide("CLM-1001", "decline", 50).status_code == 422
    assert decide("CLM-1001", "approve", -5).status_code == 422
    decide("CLM-1001", "approve", 420)
    assert decide("CLM-1001", "approve", 420).status_code == 409


def test_a_decided_claim_cannot_be_started_again():
    client.post("/api/claims/CLM-1001/start")
    decide("CLM-1001", "decline", 0)
    response = client.post("/api/claims/CLM-1001/start")
    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Claim CLM-1001 is decided and can't be started."
    )


def test_sign_off_rules():
    response = client.post(
        "/api/claims/CLM-1001/sign-off", json={"handler_id": "HND-01"}
    )
    assert response.status_code == 409
    client.post("/api/claims/CLM-1003/start")
    decide("CLM-1003", "approve", 1250)
    unknown = client.post("/api/claims/CLM-1003/sign-off", json={"handler_id": "X"})
    assert unknown.status_code == 404
    with db.connect() as conn:
        record = {"handler_id": "HND-03", "can_approve_over_limit": False}
        conn.execute(
            "UPDATE handlers SET record = ? WHERE handler_id = 'HND-03'",
            (json.dumps(record),),
        )
    refused = client.post(
        "/api/claims/CLM-1003/sign-off", json={"handler_id": "HND-03"}
    )
    assert refused.status_code == 403
    assert status("CLM-1003") == "awaiting_sign_off"


def test_unknown_claim_steps():
    assert client.get("/api/claims/CLM-9999/steps").status_code == 404
