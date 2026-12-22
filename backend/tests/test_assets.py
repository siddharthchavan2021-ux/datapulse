import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.seed_assets import seed_synthetic_assets
from app.db.session import Base, get_db
from app.main import app


@pytest.fixture()
def test_db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    with TestingSessionLocal() as db:
        seed_synthetic_assets(db)
        yield db

    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture()
def api_client(test_db_session):
    def override_get_db():
        yield test_db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def test_list_assets_returns_synthetic_catalog(api_client):
    response = api_client.get("/api/v1/assets")
    assert response.status_code == 200
    payload = response.json()

    assert payload["total"] == 5
    assert payload["is_synthetic_dataset"] is True
    assert set(payload["domains"]) == {"Commerce", "Customer", "Finance"}
    assert set(payload["asset_types"]) == {"table", "view", "mart"}

    slugs = {item["slug"] for item in payload["items"]}
    assert slugs == {
        "raw_orders",
        "raw_customers",
        "raw_payments",
        "stg_orders_enriched",
        "daily_revenue_summary",
    }
    assert all(item["is_synthetic"] is True for item in payload["items"])
    assert all(item["column_count"] >= 6 for item in payload["items"])


def test_list_assets_supports_filters_and_search(api_client):
    by_domain = api_client.get("/api/v1/assets", params={"domain": "Finance"})
    assert by_domain.status_code == 200
    finance_slugs = {item["slug"] for item in by_domain.json()["items"]}
    assert finance_slugs == {"raw_payments", "daily_revenue_summary"}

    by_type = api_client.get("/api/v1/assets", params={"asset_type": "mart"})
    assert by_type.status_code == 200
    assert [item["slug"] for item in by_type.json()["items"]] == ["daily_revenue_summary"]

    by_search = api_client.get("/api/v1/assets", params={"search": "Stripe"})
    assert by_search.status_code == 200
    assert [item["slug"] for item in by_search.json()["items"]] == ["raw_payments"]

    empty_search = api_client.get("/api/v1/assets", params={"search": "nonexistent_xyz"})
    assert empty_search.status_code == 200
    assert empty_search.json()["total"] == 0
    assert empty_search.json()["items"] == []


def test_get_asset_detail_by_slug_includes_schema_and_lineage(api_client):
    response = api_client.get("/api/v1/assets/stg_orders_enriched")
    assert response.status_code == 200
    detail = response.json()

    assert detail["name"] == "stg_orders_enriched"
    assert detail["schema_name"] == "analytics_stg"
    assert detail["is_synthetic"] is True
    assert detail["owner"]
    assert detail["source_system"]
    assert detail["update_frequency"]
    assert detail["technical_description"]
    assert detail["business_description"]

    column_names = [col["name"] for col in detail["columns"]]
    assert "order_id" in column_names
    assert "net_settled_amount" in column_names

    upstream_slugs = {edge["slug"] for edge in detail["upstream"]}
    downstream_slugs = {edge["slug"] for edge in detail["downstream"]}
    assert upstream_slugs == {"raw_orders", "raw_customers", "raw_payments"}
    assert downstream_slugs == {"daily_revenue_summary"}


def test_get_asset_detail_by_numeric_id_and_404(api_client):
    listing = api_client.get("/api/v1/assets").json()["items"]
    first_id = listing[0]["id"]
    by_id = api_client.get(f"/api/v1/assets/{first_id}")
    assert by_id.status_code == 200
    assert by_id.json()["id"] == first_id

    missing = api_client.get("/api/v1/assets/does_not_exist")
    assert missing.status_code == 404


def test_seed_is_idempotent(test_db_session):
    second_run = seed_synthetic_assets(test_db_session)
    assert second_run["created_assets"] == 0
    assert second_run["created_edges"] == 0
    assert second_run["total_assets"] == 5
