"""Idempotent seed data for the Data Discovery synthetic demo catalog.

All records are explicitly flagged with ``is_synthetic=True`` and represent
fictional enterprise metadata for WCE Hackathon 2027 (PS02) demonstration.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import Base, SessionLocal, engine
from app.models.asset import AssetColumn, AssetLineage, DataAsset

SYNTHETIC_ASSETS = [
    {
        "slug": "raw_orders",
        "name": "raw_orders",
        "schema_name": "raw_commerce",
        "asset_type": "table",
        "domain": "Commerce",
        "technical_description": (
            "Append-only ingestion table replicated from the transactional Orders OLTP database "
            "using scheduled CDC micro-batches. Partitioned logically by placed_at date and "
            "keyed by immutable order_id UUID."
        ),
        "business_description": (
            "System of record for every checkout order placed across web and mobile storefronts, "
            "capturing order lifecycle state, gross value, and currency prior to payment "
            "reconciliation."
        ),
        "owner": "Priya Nair · Commerce Data Engineering",
        "source_system": "PostgreSQL Orders OLTP",
        "update_frequency": "Every 15 minutes",
        "tags": ["synthetic", "tier-1", "cdc", "orders"],
        "is_synthetic": True,
        "columns": [
            {
                "name": "order_id",
                "data_type": "uuid",
                "is_nullable": False,
                "is_primary_key": True,
                "description": "Globally unique checkout order identifier.",
            },
            {
                "name": "customer_id",
                "data_type": "uuid",
                "is_nullable": False,
                "is_primary_key": False,
                "description": "Foreign reference to the ordering customer account.",
            },
            {
                "name": "order_status",
                "data_type": "varchar(32)",
                "is_nullable": False,
                "is_primary_key": False,
                "description": "Lifecycle status: pending, confirmed, shipped, or cancelled.",
            },
            {
                "name": "gross_amount",
                "data_type": "numeric(12,2)",
                "is_nullable": False,
                "is_primary_key": False,
                "description": "Pre-refund order total including tax and shipping.",
            },
            {
                "name": "currency_code",
                "data_type": "char(3)",
                "is_nullable": False,
                "is_primary_key": False,
                "description": "ISO 4217 three-letter currency code.",
            },
            {
                "name": "placed_at",
                "data_type": "timestamptz",
                "is_nullable": False,
                "is_primary_key": False,
                "description": "UTC timestamp when the customer submitted the order.",
            },
            {
                "name": "ingested_at",
                "data_type": "timestamptz",
                "is_nullable": False,
                "is_primary_key": False,
                "description": "UTC timestamp when the batch landed in the warehouse.",
            },
        ],
    },
    {
        "slug": "raw_customers",
        "name": "raw_customers",
        "schema_name": "raw_crm",
        "asset_type": "table",
        "domain": "Customer",
        "technical_description": (
            "Hourly REST API sync snapshot of customer account records ingested from CRM exports "
            "with upsert semantics keyed on customer_id and updated_at watermark filtering."
        ),
        "business_description": (
            "Master customer profile table providing account tier, regional segmentation, and "
            "acquisition channel attributes used across analytics and revenue reporting."
        ),
        "owner": "Arjun Kulkarni · CRM Platform Team",
        "source_system": "Salesforce CRM Sync",
        "update_frequency": "Hourly",
        "tags": ["synthetic", "crm", "master-data", "customer"],
        "is_synthetic": True,
        "columns": [
            {
                "name": "customer_id",
                "data_type": "uuid",
                "is_nullable": False,
                "is_primary_key": True,
                "description": "Unique customer account identifier shared with OLTP.",
            },
            {
                "name": "account_tier",
                "data_type": "varchar(24)",
                "is_nullable": False,
                "is_primary_key": False,
                "description": "Commercial tier classification (standard, growth, enterprise).",
            },
            {
                "name": "region_code",
                "data_type": "varchar(16)",
                "is_nullable": False,
                "is_primary_key": False,
                "description": "Operating region code assigned for regional reporting.",
            },
            {
                "name": "acquisition_channel",
                "data_type": "varchar(40)",
                "is_nullable": True,
                "is_primary_key": False,
                "description": "Attributed marketing channel from initial signup.",
            },
            {
                "name": "created_at",
                "data_type": "timestamptz",
                "is_nullable": False,
                "is_primary_key": False,
                "description": "UTC timestamp when the account record was created.",
            },
            {
                "name": "updated_at",
                "data_type": "timestamptz",
                "is_nullable": False,
                "is_primary_key": False,
                "description": "UTC timestamp of the latest CRM profile mutation.",
            },
        ],
    },
    {
        "slug": "raw_payments",
        "name": "raw_payments",
        "schema_name": "raw_finance",
        "asset_type": "table",
        "domain": "Finance",
        "technical_description": (
            "Micro-batched ledger of payment authorization, capture, and refund events collected "
            "from gateway webhooks. Idempotent deduplication is enforced on payment_id."
        ),
        "business_description": (
            "Authoritative settlement log confirming whether each customer order was successfully "
            "captured, declined, or refunded for financial reconciliation."
        ),
        "owner": "Meera Deshmukh · Payments Engineering",
        "source_system": "Stripe Webhook Pipeline",
        "update_frequency": "Every 5 minutes",
        "tags": ["synthetic", "tier-1", "finance", "webhooks"],
        "is_synthetic": True,
        "columns": [
            {
                "name": "payment_id",
                "data_type": "uuid",
                "is_nullable": False,
                "is_primary_key": True,
                "description": "Unique gateway payment transaction identifier.",
            },
            {
                "name": "order_id",
                "data_type": "uuid",
                "is_nullable": False,
                "is_primary_key": False,
                "description": "Associated commerce order identifier.",
            },
            {
                "name": "payment_method",
                "data_type": "varchar(32)",
                "is_nullable": False,
                "is_primary_key": False,
                "description": "Instrument used: card, upi, bank_transfer, or wallet.",
            },
            {
                "name": "payment_status",
                "data_type": "varchar(24)",
                "is_nullable": False,
                "is_primary_key": False,
                "description": "Settlement state: authorized, captured, failed, or refunded.",
            },
            {
                "name": "settled_amount",
                "data_type": "numeric(12,2)",
                "is_nullable": False,
                "is_primary_key": False,
                "description": "Net amount settled after payment adjustments.",
            },
            {
                "name": "settled_at",
                "data_type": "timestamptz",
                "is_nullable": True,
                "is_primary_key": False,
                "description": "UTC timestamp when funds settled (null until captured).",
            },
        ],
    },
    {
        "slug": "stg_orders_enriched",
        "name": "stg_orders_enriched",
        "schema_name": "analytics_stg",
        "asset_type": "view",
        "domain": "Commerce",
        "technical_description": (
            "Analytical SQL transformation view deduplicating raw_orders and joining customer "
            "segment metadata from raw_customers with captured payment status from raw_payments. "
            "Normalizes currencies and flags null-settlement exceptions."
        ),
        "business_description": (
            "Curated operational orders view used by commerce and finance teams to analyze paid "
            "order volume, customer tier mix, and regional fulfillment performance."
        ),
        "owner": "Rohan Joshi · Analytics Engineering",
        "source_system": "dbt Analytics Pipeline",
        "update_frequency": "Every 30 minutes",
        "tags": ["synthetic", "staging", "reconciled", "dbt"],
        "is_synthetic": True,
        "columns": [
            {
                "name": "order_id",
                "data_type": "uuid",
                "is_nullable": False,
                "is_primary_key": True,
                "description": "Deduplicated commerce order identifier.",
            },
            {
                "name": "customer_id",
                "data_type": "uuid",
                "is_nullable": False,
                "is_primary_key": False,
                "description": "Customer account identifier linked to CRM profile.",
            },
            {
                "name": "account_tier",
                "data_type": "varchar(24)",
                "is_nullable": False,
                "is_primary_key": False,
                "description": "Enriched commercial tier from raw_customers.",
            },
            {
                "name": "region_code",
                "data_type": "varchar(16)",
                "is_nullable": False,
                "is_primary_key": False,
                "description": "Normalized operating region code.",
            },
            {
                "name": "payment_status",
                "data_type": "varchar(24)",
                "is_nullable": False,
                "is_primary_key": False,
                "description": "Latest reconciled settlement status from raw_payments.",
            },
            {
                "name": "net_settled_amount",
                "data_type": "numeric(12,2)",
                "is_nullable": False,
                "is_primary_key": False,
                "description": "Captured payment amount net of refunds.",
            },
            {
                "name": "order_date",
                "data_type": "date",
                "is_nullable": False,
                "is_primary_key": False,
                "description": "UTC calendar date derived from placed_at.",
            },
        ],
    },
    {
        "slug": "daily_revenue_summary",
        "name": "daily_revenue_summary",
        "schema_name": "analytics_mart",
        "asset_type": "mart",
        "domain": "Finance",
        "technical_description": (
            "Materialized executive reporting mart aggregated by revenue_date and region_code "
            "from stg_orders_enriched and cross-checked against raw_payments settlement totals. "
            "Rebuilt incrementally over a 3-day lookback window."
        ),
        "business_description": (
            "Primary KPI dataset powering daily executive revenue dashboards, regional margin "
            "reviews, and quarterly forecasting models."
        ),
        "owner": "Ananya Rao · Finance Analytics",
        "source_system": "Executive BI Warehouse",
        "update_frequency": "Daily at 06:00 IST",
        "tags": ["synthetic", "tier-1", "executive", "kpi-mart"],
        "is_synthetic": True,
        "columns": [
            {
                "name": "revenue_date",
                "data_type": "date",
                "is_nullable": False,
                "is_primary_key": True,
                "description": "Reporting calendar date (composite PK part 1).",
            },
            {
                "name": "region_code",
                "data_type": "varchar(16)",
                "is_nullable": False,
                "is_primary_key": True,
                "description": "Operating region code (composite PK part 2).",
            },
            {
                "name": "paid_order_count",
                "data_type": "integer",
                "is_nullable": False,
                "is_primary_key": False,
                "description": "Total distinct paid orders settled on revenue_date.",
            },
            {
                "name": "gross_revenue",
                "data_type": "numeric(14,2)",
                "is_nullable": False,
                "is_primary_key": False,
                "description": "Sum of gross captured order revenue.",
            },
            {
                "name": "refund_amount",
                "data_type": "numeric(14,2)",
                "is_nullable": False,
                "is_primary_key": False,
                "description": "Total refunds attributed to revenue_date.",
            },
            {
                "name": "net_revenue",
                "data_type": "numeric(14,2)",
                "is_nullable": False,
                "is_primary_key": False,
                "description": "Gross revenue minus refund adjustments.",
            },
            {
                "name": "refreshed_at",
                "data_type": "timestamptz",
                "is_nullable": False,
                "is_primary_key": False,
                "description": "UTC timestamp when this mart partition was refreshed.",
            },
        ],
    },
]

SYNTHETIC_LINEAGE = [
    {
        "upstream_slug": "raw_orders",
        "downstream_slug": "stg_orders_enriched",
        "relationship_type": "transforms",
        "description": "Deduplicates raw checkout records and casts order timestamps to order_date.",
    },
    {
        "upstream_slug": "raw_customers",
        "downstream_slug": "stg_orders_enriched",
        "relationship_type": "enriches",
        "description": "Joins account_tier and region_code onto orders by customer_id.",
    },
    {
        "upstream_slug": "raw_payments",
        "downstream_slug": "stg_orders_enriched",
        "relationship_type": "reconciles",
        "description": "Matches payment_status and net_settled_amount onto orders by order_id.",
    },
    {
        "upstream_slug": "stg_orders_enriched",
        "downstream_slug": "daily_revenue_summary",
        "relationship_type": "aggregates",
        "description": "Summarizes daily paid order counts and net revenue by region_code.",
    },
    {
        "upstream_slug": "raw_payments",
        "downstream_slug": "daily_revenue_summary",
        "relationship_type": "verifies_settlements",
        "description": "Cross-checks aggregated mart totals against settled refund ledger entries.",
    },
]


def seed_synthetic_assets(db: Session) -> dict[str, int]:
    """Insert synthetic demo assets, columns, and lineage edges idempotently."""
    existing_assets = {
        asset.slug: asset for asset in db.scalars(select(DataAsset)).all()
    }
    created_assets = 0
    created_edges = 0

    for spec in SYNTHETIC_ASSETS:
        if spec["slug"] in existing_assets:
            continue

        asset = DataAsset(
            slug=spec["slug"],
            name=spec["name"],
            schema_name=spec["schema_name"],
            asset_type=spec["asset_type"],
            domain=spec["domain"],
            technical_description=spec["technical_description"],
            business_description=spec["business_description"],
            owner=spec["owner"],
            source_system=spec["source_system"],
            update_frequency=spec["update_frequency"],
            tags=spec["tags"],
            is_synthetic=spec["is_synthetic"],
        )
        for index, col in enumerate(spec["columns"], start=1):
            asset.columns.append(
                AssetColumn(
                    ordinal_position=index,
                    name=col["name"],
                    data_type=col["data_type"],
                    is_nullable=col["is_nullable"],
                    is_primary_key=col["is_primary_key"],
                    description=col["description"],
                )
            )
        db.add(asset)
        db.flush()
        existing_assets[asset.slug] = asset
        created_assets += 1

    existing_edges = {
        (edge.upstream_asset_id, edge.downstream_asset_id)
        for edge in db.scalars(select(AssetLineage)).all()
    }

    for edge_spec in SYNTHETIC_LINEAGE:
        upstream = existing_assets.get(edge_spec["upstream_slug"])
        downstream = existing_assets.get(edge_spec["downstream_slug"])
        if not upstream or not downstream:
            continue
        key = (upstream.id, downstream.id)
        if key in existing_edges:
            continue
        db.add(
            AssetLineage(
                upstream_asset_id=upstream.id,
                downstream_asset_id=downstream.id,
                relationship_type=edge_spec["relationship_type"],
                description=edge_spec["description"],
            )
        )
        existing_edges.add(key)
        created_edges += 1

    db.commit()
    return {
        "created_assets": created_assets,
        "created_edges": created_edges,
        "total_assets": len(existing_assets),
    }


def main() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        result = seed_synthetic_assets(db)
    print(
        f"Seed complete (synthetic demo data): "
        f"{result['created_assets']} assets added, "
        f"{result['created_edges']} lineage edges added, "
        f"{result['total_assets']} total assets."
    )


if __name__ == "__main__":
    main()
