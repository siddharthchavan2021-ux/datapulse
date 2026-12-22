import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.seed_assets import seed_synthetic_assets
from app.db.seed_observability import seed_synthetic_observability
from app.db.session import Base, get_db
from app.main import app
from app.services.governance_service import generate_governance_findings


def _make_engine():
    return create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )


@pytest.fixture()
def seeded_db():
    engine = _make_engine()
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)
    with TestingSession() as db:
        seed_synthetic_assets(db)
        seed_synthetic_observability(db)
        generate_governance_findings(db)
        yield db
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture()
def seeded_client(seeded_db):
    def override_get_db():
        yield seeded_db

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


class _FailingSession:
    def scalars(self, _stmt):
        raise OperationalError("SELECT 1", {}, Exception("simulated db failure"))

    def rollback(self):
        return None


@pytest.fixture()
def failing_db_client():
    def override_get_db():
        yield _FailingSession()

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def test_finding_generation_and_idempotency(seeded_db, seeded_client):
    resp = seeded_client.get("/api/v1/governance/findings")
    assert resp.status_code == 200
    payload = resp.json()

    assert payload["is_synthetic_dataset"] is True
    assert "authentication" in payload["auth_note"].lower()
    assert payload["summary"]["total_findings"] == 4
    assert payload["summary"]["pending_count"] == 4
    assert payload["summary"]["completed_count"] == 0

    keys = {item["finding_key"] for item in payload["items"]}
    assert keys == {
        "operational-incident:raw_orders",
        "trust-threshold:raw_orders",
        "upstream-risk:stg_orders_enriched",
        "upstream-advisory:daily_revenue_summary",
    }
    assert all(item["is_automated_suggestion"] is True for item in payload["items"])

    second_run = generate_governance_findings(seeded_db)
    assert second_run["created_findings"] == 0
    assert second_run["total_findings"] == 4


def test_submit_all_three_decisions_and_preserve_history(seeded_db, seeded_client):
    findings = seeded_client.get("/api/v1/governance/findings").json()["items"]
    f1 = next(f for f in findings if f["finding_key"] == "operational-incident:raw_orders")
    f2 = next(f for f in findings if f["finding_key"] == "trust-threshold:raw_orders")

    # 1. Submit needs_review on f1
    r1 = seeded_client.post(
        f"/api/v1/governance/findings/{f1['id']}/decisions",
        json={
            "decision": "needs_review",
            "reviewer_name": "Data Steward A",
            "reviewer_note": "Checking CDC lag logs before confirming remediation plan.",
        },
    )
    assert r1.status_code == 201
    assert r1.json()["current_status"] == "needs_review"
    assert r1.json()["decision_count"] == 1

    # 2. Re-review f1 as approved — previous decision MUST be preserved!
    r2 = seeded_client.post(
        f"/api/v1/governance/findings/{f1['id']}/decisions",
        json={
            "decision": "approved",
            "reviewer_name": "Lead Steward B",
            "reviewer_note": "Confirmed stale batch issue; approved incident ticket workflow.",
        },
    )
    assert r2.status_code == 201
    body2 = r2.json()
    assert body2["current_status"] == "approved"
    assert body2["decision_count"] == 2
    assert [d["decision"] for d in body2["decisions"]] == ["approved", "needs_review"]
    assert body2["decisions"][1]["reviewer_name"] == "Data Steward A"
    assert body2["decisions"][0]["reviewer_name"] == "Lead Steward B"
    assert all(d["is_human_decision"] is True for d in body2["decisions"])

    # 3. Submit rejected on f2
    r3 = seeded_client.post(
        f"/api/v1/governance/findings/{f2['id']}/decisions",
        json={
            "decision": "rejected",
            "reviewer_name": "Analyst C",
            "reviewer_note": "Duplicate alert covered by operational incident review above.",
        },
    )
    assert r3.status_code == 201
    assert r3.json()["current_status"] == "rejected"

    # Re-running finding generator MUST NOT wipe or overwrite human decisions!
    regen = generate_governance_findings(seeded_db)
    assert regen["created_findings"] == 0
    recheck = seeded_client.get(f"/api/v1/governance/findings/{f1['id']}").json()
    assert recheck["current_status"] == "approved"
    assert recheck["decision_count"] == 2

    # Pending vs completed filters + global history
    pending = seeded_client.get("/api/v1/governance/findings", params={"review_state": "pending"})
    completed = seeded_client.get(
        "/api/v1/governance/findings", params={"review_state": "completed"}
    )
    assert pending.json()["summary"]["pending_count"] == 2
    assert len(pending.json()["items"]) == 2
    assert len(completed.json()["items"]) == 2

    history = seeded_client.get("/api/v1/governance/history")
    assert history.status_code == 200
    assert history.json()["total"] == 3


def test_decisions_do_not_modify_trust_or_monitoring(seeded_client):
    trust_before = seeded_client.get("/api/v1/trust/raw_orders").json()["assessment"]
    obs_before = seeded_client.get("/api/v1/observability", params={"asset": "raw_orders"}).json()

    findings = seeded_client.get("/api/v1/governance/findings").json()["items"]
    target = next(f for f in findings if f["asset_slug"] == "raw_orders")
    resp = seeded_client.post(
        f"/api/v1/governance/findings/{target['id']}/decisions",
        json={
            "decision": "approved",
            "reviewer_name": "Reviewer One",
            "reviewer_note": "Approving governance note should not alter automated scores.",
        },
    )
    assert resp.status_code == 201

    trust_after = seeded_client.get("/api/v1/trust/raw_orders").json()["assessment"]
    obs_after = seeded_client.get("/api/v1/observability", params={"asset": "raw_orders"}).json()

    assert trust_after["overall_score"] == trust_before["overall_score"]
    assert trust_after["trust_status"] == trust_before["trust_status"]
    assert obs_after["summary"] == obs_before["summary"]


def test_validation_rejects_invalid_inputs(seeded_client):
    finding_id = seeded_client.get("/api/v1/governance/findings").json()["items"][0]["id"]

    blank_name = seeded_client.post(
        f"/api/v1/governance/findings/{finding_id}/decisions",
        json={
            "decision": "approved",
            "reviewer_name": "   ",
            "reviewer_note": "Valid meaningful review note here.",
        },
    )
    assert blank_name.status_code == 422

    short_note = seeded_client.post(
        f"/api/v1/governance/findings/{finding_id}/decisions",
        json={
            "decision": "rejected",
            "reviewer_name": "Reviewer",
            "reviewer_note": "Too short",
        },
    )
    assert short_note.status_code == 422

    bad_decision = seeded_client.post(
        f"/api/v1/governance/findings/{finding_id}/decisions",
        json={
            "decision": "dismissed",
            "reviewer_name": "Reviewer",
            "reviewer_note": "This decision enum value is unsupported.",
        },
    )
    assert bad_decision.status_code == 422


def test_filters_invalid_ids_and_404(seeded_client):
    crit = seeded_client.get("/api/v1/governance/findings", params={"severity": "critical"})
    assert crit.status_code == 200
    assert len(crit.json()["items"]) == 2

    by_asset = seeded_client.get(
        "/api/v1/governance/findings", params={"asset": "daily_revenue_summary"}
    )
    assert by_asset.status_code == 200
    assert len(by_asset.json()["items"]) == 1

    assert seeded_client.get("/api/v1/governance/findings/abc").status_code == 422
    assert seeded_client.get("/api/v1/governance/findings/0").status_code == 422
    assert seeded_client.get("/api/v1/governance/findings/9999").status_code == 404
    assert (
        seeded_client.post(
            "/api/v1/governance/findings/9999/decisions",
            json={
                "decision": "approved",
                "reviewer_name": "Reviewer",
                "reviewer_note": "Attempt to review a missing finding record.",
            },
        ).status_code
        == 404
    )


def test_governance_503_on_database_error(failing_db_client):
    assert failing_db_client.get("/api/v1/governance/findings").status_code == 503
    assert failing_db_client.get("/api/v1/governance/history").status_code == 503
    assert failing_db_client.get("/api/v1/governance/findings/1").status_code == 503
    assert (
        failing_db_client.post(
            "/api/v1/governance/findings/1/decisions",
            json={
                "decision": "approved",
                "reviewer_name": "Reviewer",
                "reviewer_note": "Should return 503 when database fails.",
            },
        ).status_code
        == 503
    )
