import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.seed_assets import seed_synthetic_assets
from app.db.seed_observability import (
    evaluate_freshness,
    evaluate_volume,
    seed_synthetic_observability,
)
from app.db.session import Base, get_db
from app.main import app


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


def test_threshold_evaluators_classify_boundaries():
    status_ok, _, _ = evaluate_freshness(15, 15, 20, 45, "demo_table")
    status_warn, _, _ = evaluate_freshness(20, 15, 20, 45, "demo_table")
    status_fail, _, _ = evaluate_freshness(45, 15, 20, 45, "demo_table")
    assert (status_ok, status_warn, status_fail) == ("healthy", "warning", "failed")

    vol_ok, _, _ = evaluate_volume(900, 1000, 20, 50, "demo_table")
    vol_warn, _, _ = evaluate_volume(800, 1000, 20, 50, "demo_table")
    vol_fail, _, _ = evaluate_volume(500, 1000, 20, 50, "demo_table")
    assert (vol_ok, vol_warn, vol_fail) == ("healthy", "warning", "failed")


def test_latest_observability_returns_ten_monitors_and_injected_issues(seeded_client):
    response = seeded_client.get("/api/v1/observability")
    assert response.status_code == 200
    payload = response.json()

    assert payload["is_synthetic_dataset"] is True
    summary = payload["summary"]
    assert summary["total_monitors"] == 10
    assert summary["failed_count"] == 2
    assert summary["warning_count"] == 1
    assert summary["healthy_count"] == 7
    assert summary["injected_issue_count"] == 3

    by_key = {(item["asset_slug"], item["signal_type"]): item for item in payload["items"]}
    assert len(by_key) == 10

    raw_orders_fresh = by_key[("raw_orders", "freshness")]
    assert raw_orders_fresh["status"] == "failed"
    assert raw_orders_fresh["is_injected_issue"] is True
    assert raw_orders_fresh["is_synthetic"] is True
    assert raw_orders_fresh["observed_value"] == 128.0
    assert raw_orders_fresh["expected_value"] == 15.0

    raw_orders_vol = by_key[("raw_orders", "volume")]
    assert raw_orders_vol["status"] == "failed"
    assert raw_orders_vol["is_injected_issue"] is True
    assert raw_orders_vol["observed_value"] == 2150.0

    stg_fresh = by_key[("stg_orders_enriched", "freshness")]
    assert stg_fresh["status"] == "warning"
    assert stg_fresh["is_injected_issue"] is True
    correlated = stg_fresh["correlated_upstream_issues"]
    assert len(correlated) == 2
    assert all(item["asset_slug"] == "raw_orders" for item in correlated)
    assert all("does not prove causation" in item["note"].lower() for item in correlated)


def test_observability_filters(seeded_client):
    by_status = seeded_client.get("/api/v1/observability", params={"status": "failed"})
    assert by_status.status_code == 200
    assert len(by_status.json()["items"]) == 2
    assert all(item["asset_slug"] == "raw_orders" for item in by_status.json()["items"])

    by_signal = seeded_client.get("/api/v1/observability", params={"signal_type": "volume"})
    assert by_signal.status_code == 200
    assert len(by_signal.json()["items"]) == 5

    by_asset = seeded_client.get("/api/v1/observability", params={"asset": "raw_payments"})
    assert by_asset.status_code == 200
    assert len(by_asset.json()["items"]) == 2
    assert all(item["status"] == "healthy" for item in by_asset.json()["items"])

    empty_match = seeded_client.get(
        "/api/v1/observability",
        params={"asset": "raw_payments", "status": "failed"},
    )
    assert empty_match.status_code == 200
    assert empty_match.json()["items"] == []


def test_observability_history_chronological_and_limited(seeded_client):
    asc_resp = seeded_client.get(
        "/api/v1/observability/history",
        params={"asset": "raw_orders", "signal_type": "freshness", "order": "asc"},
    )
    assert asc_resp.status_code == 200
    asc_items = asc_resp.json()["items"]
    assert len(asc_items) == 4
    assert [item["status"] for item in asc_items] == ["healthy", "warning", "failed", "failed"]
    timestamps = [item["detected_at"] for item in asc_items]
    assert timestamps == sorted(timestamps)

    desc_resp = seeded_client.get(
        "/api/v1/observability/history",
        params={"limit": 10, "order": "desc"},
    )
    assert desc_resp.status_code == 200
    desc_payload = desc_resp.json()
    assert desc_payload["total"] == 40
    assert len(desc_payload["items"]) == 10
    desc_ts = [item["detected_at"] for item in desc_payload["items"]]
    assert desc_ts == sorted(desc_ts, reverse=True)


def test_asset_observability_detail_and_404(seeded_client):
    resp = seeded_client.get("/api/v1/observability/stg_orders_enriched")
    assert resp.status_code == 200
    detail = resp.json()
    assert detail["asset_slug"] == "stg_orders_enriched"
    assert len(detail["configs"]) == 2
    assert len(detail["latest_checks"]) == 2
    assert len(detail["history"]) == 8

    missing = seeded_client.get("/api/v1/observability/does_not_exist")
    assert missing.status_code == 404


def test_observability_seed_is_idempotent(seeded_db):
    second = seed_synthetic_observability(seeded_db)
    assert second["created_configs"] == 0
    assert second["created_results"] == 0
    assert second["total_configs"] == 10
    assert second["total_results"] == 40


def test_observability_endpoints_return_503_on_database_error(failing_db_client):
    assert failing_db_client.get("/api/v1/observability").status_code == 503
    assert failing_db_client.get("/api/v1/observability/history").status_code == 503
    assert failing_db_client.get("/api/v1/observability/raw_orders").status_code == 503
