import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.lineage import _collect_reachable
from app.db.seed_assets import seed_synthetic_assets
from app.db.seed_observability import evaluate_freshness, seed_synthetic_observability
from app.db.session import Base, get_db
from app.main import app
from app.services.governance_service import generate_governance_findings
from app.services.reconciliation_engine import ReconciliationInput, evaluate_reconciliation
from app.services.simulation_service import ensure_operations_initialized


def _make_engine():
    return create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )


@pytest.fixture()
def full_client():
    engine = _make_engine()
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)
    with TestingSession() as db:
        seed_synthetic_assets(db)
        seed_synthetic_observability(db)
        generate_governance_findings(db)
        ensure_operations_initialized(db)

        def override_get_db():
            yield db

        app.dependency_overrides[get_db] = override_get_db
        try:
            yield TestClient(app)
        finally:
            app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_freshness_boundaries_15_16_20_45():
    s15, _, msg15 = evaluate_freshness(15, 15, 20, 45, "raw_orders")
    s16, _, msg16 = evaluate_freshness(16, 15, 20, 45, "raw_orders")
    s20, _, msg20 = evaluate_freshness(20, 15, 20, 45, "raw_orders")
    s45, _, msg45 = evaluate_freshness(45, 15, 20, 45, "raw_orders")

    assert s15 == "healthy" and "within sla" in msg15.lower()
    assert s16 == "healthy"
    assert "within sla" not in msg16.lower()
    assert "slightly above target" in msg16.lower()
    assert s20 == "warning" and "warning threshold" in msg20.lower()
    assert s45 == "failed" and "failure threshold" in msg45.lower()


def test_reconciliation_all_edge_cases():
    # Match
    matched = evaluate_reconciliation(
        ReconciliationInput("src", "dst", "W1", "W1", 12400, 12400, historical_baseline_count=12400)
    )
    assert matched.status == "matched" and matched.reconciliation_rate_pct == 100.0

    # Probable ingestion failure (Scenario A)
    mismatch = evaluate_reconciliation(
        ReconciliationInput("src", "dst", "W1", "W1", 12400, 2150, historical_baseline_count=12400)
    )
    assert mismatch.status == "mismatch"
    assert mismatch.discrepancy_count == 10250.0
    assert mismatch.reconciliation_rate_pct == 17.34

    # Genuine business decline (Scenario B)
    decline = evaluate_reconciliation(
        ReconciliationInput("src", "dst", "W1", "W1", 2150, 2150, historical_baseline_count=12400)
    )
    assert decline.status == "possible_business_decline"
    assert decline.reconciliation_rate_pct == 100.0

    # Unavailable source evidence (Scenario C)
    missing = evaluate_reconciliation(
        ReconciliationInput("src", "dst", "W1", "W1", None, 2150)
    )
    assert missing.status == "insufficient_evidence"

    # Legitimate filtering transformation (Scenario D)
    filtered = evaluate_reconciliation(
        ReconciliationInput(
            "src", "dst", "W1", "W1", 12400, 12000,
            expected_destination_count=12000,
            transformation_rule="Exclude test orders",
        )
    )
    assert filtered.status == "legitimate_transformation"

    # Zero expected records
    zero_ok = evaluate_reconciliation(ReconciliationInput("src", "dst", "W1", "W1", 0, 0))
    assert zero_ok.status == "matched" and zero_ok.reconciliation_rate_pct == 100.0
    zero_surplus = evaluate_reconciliation(ReconciliationInput("src", "dst", "W1", "W1", 0, 5))
    assert zero_surplus.status == "unexpected_surplus"

    # Unexpected additional records
    surplus = evaluate_reconciliation(ReconciliationInput("src", "dst", "W1", "W1", 100, 110))
    assert surplus.status == "unexpected_surplus"

    # Mismatched intervals
    interval = evaluate_reconciliation(ReconciliationInput("src", "dst", "W1", "W2", 100, 100))
    assert interval.status == "interval_mismatch"

    # Equal counts but different aggregate amounts
    content = evaluate_reconciliation(
        ReconciliationInput(
            "src", "dst", "W1", "W1", 100, 100,
            source_total_amount=5000.0, destination_total_amount=4500.0,
        )
    )
    assert content.status == "content_mismatch" and content.amount_discrepancy == 500.0


def test_purpose_aware_trust_assessment_on_daily_revenue_summary(full_client):
    daily = full_client.get(
        "/api/v1/trust/daily_revenue_summary/assessment",
        params={"purpose": "daily_revenue_reporting"},
    ).json()
    assert daily["health_score"] == 95.0
    assert daily["recommendation"] == "HOLD_FOR_REVIEW"

    fin = full_client.get(
        "/api/v1/trust/daily_revenue_summary/assessment",
        params={"purpose": "financial_reconciliation"},
    ).json()
    assert fin["recommendation"] == "HOLD_FOR_REVIEW"

    eda = full_client.get(
        "/api/v1/trust/daily_revenue_summary/assessment",
        params={"purpose": "exploratory_analysis"},
    ).json()
    assert eda["recommendation"] == "USE_WITH_CAUTION"

    hist_ok = full_client.get(
        "/api/v1/trust/daily_revenue_summary/assessment",
        params={
            "purpose": "historical_trend_analysis",
            "reporting_period": "BATCH-SEED-PREV-000",
            "verified_historical_snapshot": True,
        },
    ).json()
    assert hist_ok["recommendation"] == "RECOMMENDED_FOR_USE"

    hist_unverified = full_client.get(
        "/api/v1/trust/daily_revenue_summary/assessment",
        params={
            "purpose": "historical_trend_analysis",
            "reporting_period": "2026-11-unknown",
            "verified_historical_snapshot": False,
        },
    ).json()
    assert hist_unverified["recommendation"] == "INSUFFICIENT_EVIDENCE"


def test_dashboard_simulation_recovery_unique_incidents_and_governance(full_client):
    # Initial baseline summary
    s0 = full_client.get("/api/v1/dashboard/summary").json()["metrics"]
    assert s0["total_data_assets"] == 5
    assert s0["active_incidents"] == 1
    assert s0["failed_quality_checks"] == 2
    assert s0["warning_quality_checks"] == 1
    assert s0["healthy_quality_checks"] == 7

    # Repeated failure simulation MUST be idempotent (no duplicate incident!)
    dup = full_client.post("/api/v1/simulation/failure", json={"scenario": "pipeline_failure"}).json()
    assert dup["already_active"] is True
    assert dup["incident_code"] == "INC-0001"
    assert full_client.get("/api/v1/incidents").json()["total"] == 1

    # Record a human decision on INC-0001 finding
    findings = full_client.get("/api/v1/governance/findings").json()["items"]
    inc1_finding = next(f for f in findings if f["finding_key"] == "operational-incident:raw_orders")
    dec = full_client.post(
        f"/api/v1/governance/findings/{inc1_finding['id']}/decisions",
        json={
            "decision": "approved",
            "reviewer_name": "Steward One",
            "reviewer_note": "Approved remediation plan for INC-0001 before recovery.",
        },
    )
    assert dec.status_code == 201

    # Recover pipeline -> all 10 healthy, INC-0001 RESOLVED, decision preserved!
    rec = full_client.post("/api/v1/simulation/recover").json()
    assert "INC-0001" in rec["resolved_incidents"]

    s_rec = full_client.get("/api/v1/dashboard/summary").json()["metrics"]
    assert s_rec["active_incidents"] == 0
    assert s_rec["failed_quality_checks"] == 0
    assert s_rec["healthy_quality_checks"] == 10
    assert full_client.get(f"/api/v1/governance/findings/{inc1_finding['id']}").json()["current_status"] == "approved"

    # Trigger NEW business decline failure -> creates NEW unique INC-0002 & contradicting RCA!
    bd = full_client.post("/api/v1/simulation/failure", json={"scenario": "business_decline"}).json()
    assert bd["already_active"] is False
    assert bd["incident_code"] == "INC-0002"
    rca_bd = full_client.get("/api/v1/rca/analysis/INC-0002").json()
    assert rca_bd["plausibility_level"] == "Low"
    assert len(rca_bd["contradicting_evidence"]) >= 1

    # New incident MUST get its own pending governance finding (prior approval NOT reused!)
    f_after = full_client.get("/api/v1/governance/findings").json()["items"]
    inc2_finding = next(f for f in f_after if f["finding_key"] == "incident-review:INC-0002")
    assert inc2_finding["current_status"] == "pending"

    # Trigger source_unavailable -> missing evidence surfaced
    su = full_client.post("/api/v1/simulation/failure", json={"scenario": "source_unavailable"}).json()
    assert su["incident_code"] == "INC-0003"
    rca_su = full_client.get("/api/v1/rca/analysis/INC-0003").json()
    assert rca_su["plausibility_level"] == "Low"
    assert len(rca_su["missing_evidence"]) >= 1

    # Reset without confirm=true rejected (400)
    assert full_client.post("/api/v1/simulation/reset", json={"confirm": False}).status_code == 400
    # Reset with confirm=true restores INC-0001 cleanly
    rst = full_client.post("/api/v1/simulation/reset", json={"confirm": True})
    assert rst.status_code == 200
    assert full_client.get("/api/v1/simulation/status").json()["active_incident_code"] == "INC-0001"


def test_lineage_impact_and_cycle_safety(full_client):
    impact = full_client.get("/api/v1/lineage/impact/INC-0001").json()
    by_slug = {n["slug"]: n for n in impact["nodes"]}
    assert by_slug["raw_orders"]["impact_class"] == "origin_failure"
    assert by_slug["stg_orders_enriched"]["impact_class"] == "warning_degraded"
    assert by_slug["daily_revenue_summary"]["impact_class"] == "potential_impact"
    assert by_slug["raw_customers"]["impact_class"] == "healthy"

    # Cyclic adjacency A <-> B must terminate cleanly
    cyclic = {1: [2], 2: [1, 3], 3: [1]}
    assert _collect_reachable(1, cyclic) == {2, 3}
