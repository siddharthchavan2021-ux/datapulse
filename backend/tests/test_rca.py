from datetime import datetime, timezone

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
from app.models.observability import MonitorConfig, MonitoringCheckResult


def _make_engine():
    return create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )


@pytest.fixture()
def seeded_client():
    engine = _make_engine()
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    with TestingSession() as db:
        seed_synthetic_assets(db)
        seed_synthetic_observability(db)

        def override_get_db():
            yield db

        app.dependency_overrides[get_db] = override_get_db
        try:
            yield TestClient(app)
        finally:
            app.dependency_overrides.clear()

    Base.metadata.drop_all(bind=engine)
    engine.dispose()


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


def test_list_rca_incidents_and_raw_orders_ranking(seeded_client):
    list_resp = seeded_client.get("/api/v1/rca/incidents")
    assert list_resp.status_code == 200
    list_data = list_resp.json()

    assert list_data["total"] == 1
    assert list_data["is_synthetic_dataset"] is True
    inc = list_data["incidents"][0]
    assert inc["incident_id"] == "inc-raw_orders"
    assert inc["status"] == "open"
    assert inc["severity"] == "critical"
    assert inc["affected_asset_count"] == 2
    assert inc["observed_signal_count"] == 3
    assert inc["potentially_affected_count"] == 1
    assert inc["top_candidate_slug"] == "raw_orders"
    assert inc["confidence_label"] == "High Plausibility"
    assert inc["evidence_complete"] is True
    assert inc["detected_at"].startswith("2026-12-20T11:15:00")

    detail_resp = seeded_client.get("/api/v1/rca/incidents/inc-raw_orders")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()

    assert "does not prove" in detail["disclaimer"].lower()
    candidates = detail["candidates"]
    assert [c["asset_slug"] for c in candidates] == ["raw_orders", "stg_orders_enriched"]

    top, second = candidates[0], candidates[1]
    assert top["rank"] == 1
    assert top["plausibility_score"] > second["plausibility_score"]
    assert len(top["score_breakdown"]) == 4
    assert sum(f["score"] for f in top["score_breakdown"]) == pytest.approx(
        top["plausibility_score"], abs=0.2
    )
    assert "does not prove" in top["uncertainty_note"].lower()

    assert len(second["score_breakdown"]) == 4
    assert second["failing_upstream_slugs"] == ["raw_orders"]
    assert sum(f["score"] for f in second["score_breakdown"]) == pytest.approx(
        second["plausibility_score"], abs=0.2
    )


def test_rca_impact_paths_healthy_upstreams_and_evidence(seeded_client):
    detail = seeded_client.get("/api/v1/rca/incidents/inc-raw_orders").json()

    healthy_slugs = {item["asset_slug"] for item in detail["checked_healthy_upstreams"]}
    assert healthy_slugs == {"raw_customers", "raw_payments"}
    for healthy in detail["checked_healthy_upstreams"]:
        assert healthy["all_healthy"] is True
        assert len(healthy["latest_observations"]) >= 1

    impact = detail["impact"]
    assert impact["origin_candidate_slug"] == "raw_orders"
    assert impact["observed_issue_slugs"] == ["stg_orders_enriched"]
    assert impact["potentially_affected_slugs"] == ["daily_revenue_summary"]

    path_targets = {p["to_slug"]: p for p in impact["dependency_paths"]}
    assert "stg_orders_enriched" in path_targets
    assert path_targets["stg_orders_enriched"]["impact_classification"] == "observed_issue"
    assert "daily_revenue_summary" in path_targets
    assert path_targets["daily_revenue_summary"]["impact_classification"] == "potentially_affected"
    assert path_targets["daily_revenue_summary"]["node_slugs"] == [
        "raw_orders",
        "stg_orders_enriched",
        "daily_revenue_summary",
    ]
    assert path_targets["daily_revenue_summary"]["relationship_types"] == [
        "transforms",
        "aggregates",
    ]

    evidence = detail["evidence"]
    assert len(evidence) > 0
    timestamps = [ev["detected_at"] for ev in evidence]
    assert timestamps == sorted(timestamps)
    assert all("expected_value" in ev and "observed_value" in ev for ev in evidence)
    assert all(ev["is_synthetic"] is True for ev in evidence)


def test_rca_missing_history_lowers_confidence():
    engine = _make_engine()
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    with TestingSession() as db:
        asset = DataAsset(
            slug="orphan_table",
            name="orphan_table",
            schema_name="raw_demo",
            asset_type="table",
            domain="Demo",
            technical_description="Demo asset with single observation.",
            business_description="Demo asset for incomplete-evidence test.",
            owner="Demo Owner",
            source_system="Demo Source",
            update_frequency="Hourly",
            tags=["synthetic"],
            is_synthetic=True,
        )
        db.add(asset)
        db.flush()
        cfg = MonitorConfig(
            asset_id=asset.id,
            signal_type="freshness",
            expected_value=60.0,
            expected_unit="minutes",
            warning_threshold=75.0,
            failure_threshold=120.0,
            description="Single check config.",
            is_synthetic=True,
        )
        db.add(cfg)
        db.flush()
        db.add(
            MonitoringCheckResult(
                asset_id=asset.id,
                config_id=cfg.id,
                run_key="only-one",
                signal_type="freshness",
                status="failed",
                expected_value=60.0,
                observed_value=200.0,
                expected_unit="minutes",
                deviation_pct=None,
                explanation="Simulated single check without history or deviation.",
                scenario_tag="incomplete_evidence",
                is_injected_issue=True,
                is_synthetic=True,
                detected_at=datetime(2026, 12, 20, 12, 0, 0, tzinfo=timezone.utc),
            )
        )
        db.commit()

        def override_get_db():
            yield db

        app.dependency_overrides[get_db] = override_get_db
        try:
            client = TestClient(app)
            resp = client.get("/api/v1/rca/incidents/inc-orphan_table")
            assert resp.status_code == 200
            cand = resp.json()["candidates"][0]
            assert cand["evidence_complete"] is False
            assert cand["confidence_label"] == "Low Plausibility (Incomplete Evidence)"
            timing = next(f for f in cand["score_breakdown"] if f["key"] == "onset_timing")
            assert timing["score"] == 0.0
            assert "incomplete evidence" in cand["uncertainty_note"].lower()
        finally:
            app.dependency_overrides.clear()

    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_rca_returns_empty_when_all_monitors_healthy():
    engine = _make_engine()
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    with TestingSession() as db:
        seed_synthetic_assets(db)
        first_asset = db.query(DataAsset).first()
        cfg = MonitorConfig(
            asset_id=first_asset.id,
            signal_type="freshness",
            expected_value=15.0,
            expected_unit="minutes",
            warning_threshold=20.0,
            failure_threshold=45.0,
            description="Healthy check.",
            is_synthetic=True,
        )
        db.add(cfg)
        db.flush()
        db.add(
            MonitoringCheckResult(
                asset_id=first_asset.id,
                config_id=cfg.id,
                run_key="healthy-only",
                signal_type="freshness",
                status="healthy",
                expected_value=15.0,
                observed_value=5.0,
                expected_unit="minutes",
                deviation_pct=-66.7,
                explanation="Healthy refresh.",
                scenario_tag="normal",
                is_injected_issue=False,
                is_synthetic=True,
                detected_at=datetime(2026, 12, 20, 12, 0, 0, tzinfo=timezone.utc),
            )
        )
        db.commit()

        def override_get_db():
            yield db

        app.dependency_overrides[get_db] = override_get_db
        try:
            client = TestClient(app)
            resp = client.get("/api/v1/rca/incidents")
            assert resp.status_code == 200
            assert resp.json()["total"] == 0
            assert resp.json()["incidents"] == []
        finally:
            app.dependency_overrides.clear()

    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_rca_404_for_unknown_incident(seeded_client):
    assert seeded_client.get("/api/v1/rca/incidents/inc-unknown").status_code == 404


def test_rca_503_on_database_error(failing_db_client):
    assert failing_db_client.get("/api/v1/rca/incidents").status_code == 503
    assert failing_db_client.get("/api/v1/rca/incidents/inc-raw_orders").status_code == 503
