import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.seed_assets import seed_synthetic_assets
from app.db.session import Base, get_db
from app.main import app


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

        def override_get_db():
            yield db

        app.dependency_overrides[get_db] = override_get_db
        try:
            yield TestClient(app)
        finally:
            app.dependency_overrides.clear()

    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture()
def empty_client():
    engine = _make_engine()
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    with TestingSession() as db:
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


def test_lineage_graph_returns_all_nodes_and_edges(seeded_client):
    response = seeded_client.get("/api/v1/lineage")
    assert response.status_code == 200
    payload = response.json()

    assert payload["total_nodes"] == 5
    assert payload["total_edges"] == 5
    assert payload["is_synthetic_dataset"] is True
    assert set(payload["asset_types"]) == {"table", "view", "mart"}

    nodes_by_slug = {node["slug"]: node for node in payload["nodes"]}
    assert set(nodes_by_slug) == {
        "raw_orders",
        "raw_customers",
        "raw_payments",
        "stg_orders_enriched",
        "daily_revenue_summary",
    }

    assert nodes_by_slug["raw_orders"]["stage"] == "source"
    assert nodes_by_slug["raw_customers"]["stage"] == "source"
    assert nodes_by_slug["raw_payments"]["stage"] == "source"
    assert nodes_by_slug["stg_orders_enriched"]["stage"] == "transformation"
    assert nodes_by_slug["daily_revenue_summary"]["stage"] == "consumer"

    for node in payload["nodes"]:
        assert node["id"] > 0
        assert node["name"]
        assert node["asset_type"]
        assert node["owner"]
        assert node["source_system"]
        assert node["is_synthetic"] is True

    edge_pairs = {
        (edge["source_slug"], edge["target_slug"], edge["relationship_type"])
        for edge in payload["edges"]
    }
    assert edge_pairs == {
        ("raw_orders", "stg_orders_enriched", "transforms"),
        ("raw_customers", "stg_orders_enriched", "enriches"),
        ("raw_payments", "stg_orders_enriched", "reconciles"),
        ("stg_orders_enriched", "daily_revenue_summary", "aggregates"),
        ("raw_payments", "daily_revenue_summary", "verifies_settlements"),
    }


def test_asset_lineage_returns_direct_and_transitive_dependencies(seeded_client):
    response = seeded_client.get("/api/v1/lineage/daily_revenue_summary")
    assert response.status_code == 200
    detail = response.json()

    assert detail["node"]["slug"] == "daily_revenue_summary"
    assert detail["total_upstream"] == 4
    assert detail["total_downstream"] == 0
    assert {node["slug"] for node in detail["upstream_nodes"]} == {
        "raw_orders",
        "raw_customers",
        "raw_payments",
        "stg_orders_enriched",
    }
    assert detail["downstream_nodes"] == []
    assert len(detail["edges"]) == 5

    stg_response = seeded_client.get("/api/v1/lineage/stg_orders_enriched")
    assert stg_response.status_code == 200
    stg_detail = stg_response.json()
    assert stg_detail["total_upstream"] == 3
    assert stg_detail["total_downstream"] == 1
    assert [node["slug"] for node in stg_detail["downstream_nodes"]] == ["daily_revenue_summary"]


def test_asset_lineage_lookup_by_id_and_404(seeded_client):
    graph = seeded_client.get("/api/v1/lineage").json()
    raw_orders_id = next(n["id"] for n in graph["nodes"] if n["slug"] == "raw_orders")

    by_id = seeded_client.get(f"/api/v1/lineage/{raw_orders_id}")
    assert by_id.status_code == 200
    detail = by_id.json()
    assert detail["node"]["slug"] == "raw_orders"
    assert detail["total_upstream"] == 0
    assert {node["slug"] for node in detail["downstream_nodes"]} == {
        "stg_orders_enriched",
        "daily_revenue_summary",
    }

    missing = seeded_client.get("/api/v1/lineage/nonexistent_asset")
    assert missing.status_code == 404


def test_lineage_graph_handles_empty_database(empty_client):
    response = empty_client.get("/api/v1/lineage")
    assert response.status_code == 200
    payload = response.json()
    assert payload["nodes"] == []
    assert payload["edges"] == []
    assert payload["total_nodes"] == 0
    assert payload["total_edges"] == 0
    assert payload["asset_types"] == []


def test_lineage_endpoints_return_503_on_database_error(failing_db_client):
    graph_resp = failing_db_client.get("/api/v1/lineage")
    assert graph_resp.status_code == 503
    assert "Database unavailable" in graph_resp.json()["detail"]

    detail_resp = failing_db_client.get("/api/v1/lineage/raw_orders")
    assert detail_resp.status_code == 503
    assert "Database unavailable" in detail_resp.json()["detail"]
