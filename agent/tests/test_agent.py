import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from agent import __main__ as cli
from agent import main
from backend.main import app

REASON = (
    "The airline canceled the flight → section 3 covers the hotel, meals and taxis."
)


class StubModel(GenericFakeChatModel):
    """A chat model that gives scripted replies in place of a real model."""

    def bind_tools(self, tools, **kwargs):
        return self


def call(name, args=None):
    return AIMessage(
        content="", tool_calls=[{"name": name, "args": args or {}, "id": name}]
    )


def script(decision, payout, pay):
    replies = [
        call("get_claim"),
        call("get_policy_wording"),
        call(
            "record_decision",
            {
                "decision": decision,
                "payout": payout,
                "reason": REASON,
                "policy_section": "3. Trip Delay",
            },
        ),
    ]
    if pay:
        replies.append(call("pay_claim", {"amount": payout}))
    replies.append(AIMessage(content=f"I decided to {decision} the claim."))
    return StubModel(messages=iter(replies))


@pytest.fixture(autouse=True)
def backend(monkeypatch):
    monkeypatch.setattr(main, "backend", lambda: TestClient(app))


def claim(claim_id):
    return TestClient(app).get(f"/api/claims/{claim_id}").json()


def recorded_steps(claim_id):
    return TestClient(app).get(f"/api/claims/{claim_id}/steps").json()


def test_approval_paid_in_full():
    reply = main.run("CLM-1001", "thread-1", script("approve", 420, pay=True))
    assert reply == "I decided to approve the claim."
    decided = claim("CLM-1001")
    assert decided["status"] == "decided"
    assert decided["decision"]["reason"] == REASON
    assert decided["payment"]["amount"] == 420
    steps = recorded_steps("CLM-1001")
    assert [s["kind"] for s in steps] == ["tool_call", "tool_result"] * 4 + ["reply"]
    assert steps[0]["content"] == "get_claim"
    assert '"claim_id": "CLM-1001"' in steps[1]["content"]
    assert steps[3]["content"].startswith("# UnderCover Travel Insurance")
    assert steps[6]["content"] == 'pay_claim {"amount": 420}'
    assert "flight → section 3" in steps[4]["content"]


def test_decline():
    main.run("CLM-1002", "thread-1", script("decline", 0, pay=False))
    decided = claim("CLM-1002")
    assert decided["status"] == "decided"
    assert decided["decision"]["decision"] == "decline"
    assert decided["payment"] is None


def test_payment_over_the_limit_is_blocked():
    main.run("CLM-1003", "thread-1", script("approve", 1250, pay=True))
    waiting = claim("CLM-1003")
    assert waiting["status"] == "awaiting_sign_off"
    assert waiting["payment"] is None
    refusal = recorded_steps("CLM-1003")[7]["content"]
    assert refusal.startswith("Refused (403): A payout over $1,000.00 needs")


def test_waiting_claims():
    main.run("CLM-1001", "thread-1", script("decline", 0, pay=False))
    waiting = main.waiting_claims()
    assert len(waiting) == 24
    assert waiting[0] == "CLM-1002"


def test_cli_works_the_waiting_claims_in_order(monkeypatch, capsys):
    worked = []
    monkeypatch.setattr(cli, "waiting_claims", lambda: ["CLM-1001", "CLM-1002"])
    monkeypatch.setattr(
        cli, "run", lambda claim_id, thread_id: worked.append(claim_id) or "Done."
    )
    cli.main([])
    assert worked == ["CLM-1001", "CLM-1002"]
    assert "CLM-1002: Done." in capsys.readouterr().out


def test_cli_works_one_claim_and_reports_a_refusal(capsys):
    main.run("CLM-1001", "thread-1", script("decline", 0, pay=False))
    cli.main(["CLM-1001"])
    assert "CLM-1001: Claim CLM-1001 is decided and can't be started." in (
        capsys.readouterr().out
    )


def test_unknown_claim_raises():
    with pytest.raises(main.Refused, match="There is no claim CLM-9999."):
        main.run("CLM-9999", "thread-1", script("decline", 0, pay=False))


def test_model_name(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    assert main.model().model_name == "openrouter/free"
    monkeypatch.setenv("MODEL_NAME", "openai/gpt-6-luna")
    assert main.model().model_name == "openai/gpt-6-luna"
    assert main.model().request_timeout == main.MODEL_TIMEOUT_SECONDS
