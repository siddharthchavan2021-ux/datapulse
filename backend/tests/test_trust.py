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
from app.models.asset import DataAsset
from app.services.trust_engine import TrustScoringConfig, evaluate_trust_assessments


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


@pytest.fixture()
def failing_db_client():
    def override_get_db():
        yield _FailingSession()

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def test_trust_scores_statuses_and_honesty_disclosures(seeded_client):
    resp = seeded_client.get("/api/v1/trust")
    assert resp.status_code == 200
    payload = resp.json()

    assert payload["is_synthetic_dataset"] is True
    rules = payload["scoring_rules"]
    assert rules["total_max"] == 100.0
    assert "not implemented yet" in rules["data_quality_scope_note"].lower()
    assert "schema drift" in rules["data_quality_scope_note"].lower()
    assert "no formal governance approval" in rules["governance_scope_note"].lower()

    summary = payload["summary"]
    assert summary["total_assets"] == 5
    assert summary["low_trust_count"] == 1
    assert summary["needs_attention_count"] == 1
    assert summary["trusted_count"] == 3
    assert summary["missing_evidence_count"] == 0
    assert summary["assets_with_advisories_count"] == 2

    by_slug = {item["slug"]: item for item in payload["items"]}

    for item in payload["items"]:
        dim_sum = round(sum(d["score"] for d in item["dimensions"]), 1)
        assert dim_sum == item["overall_score"]
        assert item["governance_approval_status"] == "not_recorded"
        assert item["governance_approval_label"] == "Governance Approval: Not Recorded"

    raw_orders = by_slug["raw_orders"]
    assert raw_orders["overall_score"] == 45.0
    assert raw_orders["trust_status"] == "Low Trust"
    assert raw_orders["direct_monitoring_status"] == "failed"

    stg = by_slug["stg_orders_enriched"]
    assert stg["overall_score"] == 75.0
    assert stg["trust_status"] == "Needs Attention"
    assert stg["direct_monitoring_status"] == "warning"
    assert stg["has_upstream_advisory"] is True
    assert any(a["asset_slug"] == "raw_orders" for a in stg["upstream_risk_advisories"])

    mart = by_slug["daily_revenue_summary"]
    assert mart["overall_score"] == 95.0
    assert mart["trust_status"] == "Trusted"
    assert mart["direct_monitoring_status"] == "healthy"
    assert mart["has_upstream_advisory"] is True
    adv_slugs = {a["asset_slug"] for a in mart["upstream_risk_advisories"]}
    assert adv_slugs == {"raw_orders", "stg_orders_enriched"}

    assert by_slug["raw_customers"]["overall_score"] == 100.0
    assert by_slug["raw_payments"]["overall_score"] == 100.0


def test_configurable_thresholds_shift_status_boundaries(seeded_db):
    assets = seeded_db.query(DataAsset).all()
    strict_cfg = TrustScoringConfig(trusted_threshold=98.0, needs_attention_threshold=70.0)
    summary, items = evaluate_trust_assessments(assets, [], [], strict_cfg)
    assert summary.trusted_count == 0
    assert all(item.trust_status in {"Needs Attention", "Low Trust"} for item in items)


def test_missing_evidence_is_distinct_from_failed_and_caps_status():
    engine = _make_engine()
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)
    with TestingSession() as db:
        seed_synthetic_assets(db)

        def override_get_db():
            yield db

        app.dependency_overrides[get_db] = override_get_db
        try:
            client = TestClient(app)
            resp = client.get("/api/v1/trust/raw_customers")
            assert resp.status_code == 200
            assessment = resp.json()["assessment"]
            assert assessment["evidence_complete"] is False
            assert assessment["direct_monitoring_status"] == "incomplete"
            assert assessment["trust_status"] != "Trusted"
            fresh = next(d for d in assessment["dimensions"] if d["key"] == "freshness")
            assert fresh["evidence_status"] == "missing_evidence"
            assert "not as a failed check" in fresh["explanation"].lower()
        finally:
            app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_trust_filters_detail_by_id_and_empty_catalog(seeded_client):
    filtered = seeded_client.get("/api/v1/trust", params={"status": "Low Trust"})
    assert filtered.status_code == 200
    assert [i["slug"] for i in filtered.json()["items"]] == ["raw_orders"]

    by_domain = seeded_client.get("/api/v1/trust", params={"domain": "Finance"})
    assert by_domain.status_code == 200
    assert {i["slug"] for i in by_domain.json()["items"]} == {
        "raw_payments",
        "daily_revenue_summary",
    }

    by_search = seeded_client.get("/api/v1/trust", params={"search": "customers"})
    assert by_search.status_code == 200
    assert [i["slug"] for i in by_search.json()["items"]] == ["raw_customers"]

    first_id = seeded_client.get("/api/v1/trust").json()["items"][0]["id"]
    detail_by_id = seeded_client.get(f"/api/v1/trust/{first_id}")
    assert detail_by_id.status_code == 200
    assert detail_by_id.json()["assessment"]["id"] == first_id


def test_trust_404_for_unknown_asset(seeded_client):
    assert seeded_client.get("/api/v1/trust/nonexistent").status_code == 404


def test_trust_503_on_database_error(failing_db_client):
    assert failing_db_client.get("/api/v1/trust").status_code == 503
    assert failing_db_client.get("/api/v1/trust/raw_orders").status_code == 503


def test_trust_empty_catalog():
    engine = _make_engine()
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)
    with TestingSession() as db:
        def override_get_db():
            yield db

        app.dependency_overrides[get_db] = override_get_db
        try:
            client = TestClient(app)
            resp = client.get("/api/v1/trust")
            assert resp.status_code == 200
            data = resp.json()
            assert data["summary"]["total_assets"] == 0
            assert data["summary"]["average_score"] == 0.0
            assert data["items"] == []
        finally:
            app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
