from pathlib import Path

from fastapi.testclient import TestClient

from backend import seed
from backend.main import app

client = TestClient(app)


def test_queue_in_order():
    claims = client.get("/api/claims").json()
    assert len(claims) == 25
    assert [c["claim_id"] for c in claims[:2]] == ["CLM-1001", "CLM-1002"]
    first = claims[0]
    assert first["status"] == "waiting"
    assert first["customer_name"] == "Maya Patel"
    assert first["amount_claimed"] == 420.0
    assert first["decision"] is None


def test_claim_in_full():
    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["status"] == "waiting"
    assert claim["story"].startswith("My flight home from Rome")
    assert claim["policy"]["policy_id"] == "POL-2001"
    assert claim["plan"]["plan"] == "premium"
    assert claim["deductible_applies_to"] == ["baggage", "emergency_medical"]
    assert claim["customer"]["previous_claims"][0]["claim_id"] == "CLM-0412"
    assert claim["decision"] is None
    assert claim["payment"] is None


def test_claim_shows_add_ons_and_hides_contact_details():
    claims = [client.get(f"/api/claims/CLM-{n}").json() for n in range(1001, 1026)]
    with_add_ons = [c for c in claims if c["policy"]["add_ons"]]
    assert with_add_ons
    claim = with_add_ons[0]
    assert [a["add_on"] for a in claim["add_ons"]] == claim["policy"]["add_ons"]
    assert set(claim["customer"]) == {
        "customer_id",
        "name",
        "customer_since",
        "previous_claims",
    }


def test_unknown_claim():
    response = client.get("/api/claims/CLM-9999")
    assert response.status_code == 404
    assert response.json() == {"detail": "There is no claim CLM-9999."}


def test_policy_wording():
    text = client.get("/api/policy-wording").json()["text"]
    assert text.startswith("# UnderCover Travel Insurance: Policy Wording")


def test_instructions():
    text = client.get("/api/instructions").json()["text"]
    assert text.startswith("You are the UnderCover Agent.")


def test_handlers():
    handlers = client.get("/api/handlers").json()
    assert [h["name"] for h in handlers] == [
        "Dana Whitfield",
        "Marcus Oyelaran",
        "Priya Raman",
    ]


def test_operations_follow_the_conventions():
    schema = app.openapi()
    for path, methods in schema["paths"].items():
        for operation in methods.values():
            assert operation["operationId"], path
            description = operation["description"]
            assert description, path
            assert "\n" not in description.strip(), path
            for parameter in operation.get("parameters", []):
                assert parameter["required"], (path, parameter["name"])
    for name, model in schema["components"]["schemas"].items():
        if "properties" in model and not name.endswith("Error"):
            assert set(model.get("required", [])) == set(model["properties"]), name


def test_seeding_never_reads_the_evals(monkeypatch):
    read: list[Path] = []
    original = Path.read_text

    def spy(self, *args, **kwargs):
        read.append(self.resolve())
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", spy)
    seed.reset()
    evals = (seed.DATA / "evals").resolve()
    assert read
    assert not [p for p in read if p.is_relative_to(evals)]


def test_startup_creates_the_database(tmp_path, monkeypatch):
    database = tmp_path / "new.db"
    monkeypatch.setenv("UNDERCOVER_DB", str(database))
    with TestClient(app) as started:
        assert database.exists()
        assert len(started.get("/api/claims").json()) == 25
