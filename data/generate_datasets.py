"""Generate reproducible synthetic retail/e-commerce datasets for DataPulse.

Creates:
  data/baseline/
    customers.csv, products.csv, sellers.csv, orders.csv, order_items.csv, payments.csv
  data/scenarios/
    stale_data/         (orders.csv, manifest.json)
    missing_records/    (orders.csv, manifest.json)
    duplicate_records/  (orders.csv, manifest.json)
    schema_change/      (orders.csv, manifest.json)
    invalid_values/     (order_items.csv, manifest.json)
    pipeline_failure/   (payments.csv, execution_log.json, manifest.json)
"""

from __future__ import annotations

import csv
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
BASELINE_DIR = BASE_DIR / "baseline"
SCENARIOS_DIR = BASE_DIR / "scenarios"

SEED = 2027
RNG = random.Random(SEED)

CITIES = [
    ("Mumbai", "MH"),
    ("Pune", "MH"),
    ("Bengaluru", "KA"),
    ("Hyderabad", "TS"),
    ("Chennai", "TN"),
    ("Delhi", "DL"),
    ("Ahmedabad", "GJ"),
    ("Kolkata", "WB"),
]

CATEGORIES = [
    ("Electronics", ["Wireless Mouse", "USB-C Hub", "Bluetooth Speaker", "Mechanical Keyboard"]),
    ("Apparel", ["Cotton Tee", "Denim Jacket", "Running Shoes", "Canvas Cap"]),
    ("Home", ["Ceramic Mug", "Desk Lamp", "Throw Pillow", "Water Bottle"]),
    ("Books", ["Data Engineering 101", "SQL Cookbook", "System Design", "Clean Code"]),
]

PAYMENT_TYPES = ["upi", "credit_card", "debit_card", "net_banking"]
ORDER_STATUSES = ["confirmed", "shipped", "delivered", "delivered", "delivered"]

BASE_TIME = datetime(2026, 12, 22, 7, 0, 0, tzinfo=timezone.utc)


def write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def generate() -> None:
    # 1. Customers (100)
    customers = []
    for i in range(1, 101):
        city, state = RNG.choice(CITIES)
        reg = BASE_TIME - timedelta(days=RNG.randint(15, 365))
        customers.append({
            "customer_id": f"CUST-{i:04d}",
            "customer_city": city,
            "customer_state": state,
            "registration_date": reg.strftime("%Y-%m-%d"),
        })

    # 2. Sellers (20)
    sellers = []
    for i in range(1, 21):
        city, state = RNG.choice(CITIES)
        sellers.append({
            "seller_id": f"SELL-{i:03d}",
            "seller_city": city,
            "seller_state": state,
        })

    # 3. Products (40)
    products = []
    pid = 1
    for cat, names in CATEGORIES:
        for idx in range(10):
            base_name = names[idx % len(names)]
            products.append({
                "product_id": f"PROD-{pid:03d}",
                "category": cat,
                "product_name": f"{base_name} v{idx + 1}",
                "unit_price": round(RNG.uniform(199, 4999), 2),
            })
            pid += 1

    # 4. Orders (200)
    orders = []
    for i in range(1, 201):
        cust = RNG.choice(customers)
        order_dt = BASE_TIME - timedelta(minutes=RNG.randint(5, 55))
        orders.append({
            "order_id": f"ORD-{i:05d}",
            "customer_id": cust["customer_id"],
            "order_date": order_dt.isoformat().replace("+00:00", "Z"),
            "order_status": RNG.choice(ORDER_STATUSES),
        })

    # 5. Order Items (~320) & Payments (200)
    order_items = []
    payments = []
    item_seq = 1
    for order in orders:
        count = RNG.choice([1, 1, 2, 2, 3])
        order_total = 0.0
        for _ in range(count):
            prod = RNG.choice(products)
            seller = RNG.choice(sellers)
            qty = RNG.randint(1, 4)
            price = prod["unit_price"]
            order_total += qty * price
            order_items.append({
                "order_item_id": f"ITEM-{item_seq:05d}",
                "order_id": order["order_id"],
                "product_id": prod["product_id"],
                "seller_id": seller["seller_id"],
                "quantity": qty,
                "price": price,
            })
            item_seq += 1

        payments.append({
            "payment_id": f"PAY-{order['order_id'].split('-')[1]}",
            "order_id": order["order_id"],
            "payment_type": RNG.choice(PAYMENT_TYPES),
            "payment_value": round(order_total, 2),
            "payment_status": "captured",
        })

    # Write baseline
    write_csv(
        BASELINE_DIR / "customers.csv",
        ["customer_id", "customer_city", "customer_state", "registration_date"],
        customers,
    )
    write_csv(
        BASELINE_DIR / "sellers.csv",
        ["seller_id", "seller_city", "seller_state"],
        sellers,
    )
    write_csv(
        BASELINE_DIR / "products.csv",
        ["product_id", "category", "product_name", "unit_price"],
        products,
    )
    write_csv(
        BASELINE_DIR / "orders.csv",
        ["order_id", "customer_id", "order_date", "order_status"],
        orders,
    )
    write_csv(
        BASELINE_DIR / "order_items.csv",
        ["order_item_id", "order_id", "product_id", "seller_id", "quantity", "price"],
        order_items,
    )
    write_csv(
        BASELINE_DIR / "payments.csv",
        ["payment_id", "order_id", "payment_type", "payment_value", "payment_status"],
        payments,
    )
    write_json(BASELINE_DIR / "manifest.json", {
        "id": "baseline",
        "name": "Clean Baseline",
        "severity": "healthy",
        "description": "Referentially consistent retail/e-commerce dataset across all 6 core business tables.",
        "primary_table": "orders",
        "tables": ["customers", "sellers", "products", "orders", "order_items", "payments"],
        "expected_rows": len(orders),
        "actual_rows": len(orders),
        "issues": [],
    })

    # Scenario 1: Stale data (timestamps 6+ hours old)
    stale_orders = [
        {
            **o,
            "order_date": (datetime.fromisoformat(o["order_date"].replace("Z", "+00:00")) - timedelta(hours=6)).isoformat().replace("+00:00", "Z"),
        }
        for o in orders
    ]
    write_csv(
        SCENARIOS_DIR / "stale_data" / "orders.csv",
        ["order_id", "customer_id", "order_date", "order_status"],
        stale_orders,
    )
    write_json(SCENARIOS_DIR / "stale_data" / "manifest.json", {
        "id": "stale_data",
        "name": "Stale Data",
        "severity": "warning",
        "description": "Orders source has not updated for 6+ hours although updates are expected hourly.",
        "primary_table": "orders",
        "tables": ["orders"],
        "expected_rows": len(orders),
        "actual_rows": len(stale_orders),
        "issues": ["Source timestamp lag: 6h 15m (SLA: 1h)", "Freshness monitor breached"],
    })

    # Scenario 2: Missing records (only 30% of expected rows)
    missing_orders = orders[:60]
    write_csv(
        SCENARIOS_DIR / "missing_records" / "orders.csv",
        ["order_id", "customer_id", "order_date", "order_status"],
        missing_orders,
    )
    write_json(SCENARIOS_DIR / "missing_records" / "manifest.json", {
        "id": "missing_records",
        "name": "Missing Records",
        "severity": "critical",
        "description": "Incomplete ingestion batch: only 60 of 200 expected order rows arrived (30% completeness).",
        "primary_table": "orders",
        "tables": ["orders"],
        "expected_rows": len(orders),
        "actual_rows": len(missing_orders),
        "issues": ["140 records missing from source batch", "Volume drop: -70% vs expected"],
    })

    # Scenario 3: Duplicate records
    dup_orders = orders + [orders[i] for i in range(15)]
    write_csv(
        SCENARIOS_DIR / "duplicate_records" / "orders.csv",
        ["order_id", "customer_id", "order_date", "order_status"],
        dup_orders,
    )
    write_json(SCENARIOS_DIR / "duplicate_records" / "manifest.json", {
        "id": "duplicate_records",
        "name": "Duplicate Records",
        "severity": "warning",
        "description": "15 duplicate order_id rows appear more than once in the same ingestion batch.",
        "primary_table": "orders",
        "tables": ["orders"],
        "expected_rows": len(orders),
        "actual_rows": len(dup_orders),
        "issues": ["15 duplicate primary keys (order_id)", "Downstream revenue inflation risk"],
    })

    # Scenario 4: Schema change (nullable/empty customer_id)
    schema_orders = []
    for idx, o in enumerate(orders):
        row = dict(o)
        if idx % 10 == 0:
            row["customer_id"] = ""
        row["order_channel"] = RNG.choice(["web", "mobile", "partner"])
        schema_orders.append(row)
    write_csv(
        SCENARIOS_DIR / "schema_change" / "orders.csv",
        ["order_id", "customer_id", "order_date", "order_status", "order_channel"],
        schema_orders,
    )
    write_json(SCENARIOS_DIR / "schema_change" / "manifest.json", {
        "id": "schema_change",
        "name": "Schema Change",
        "severity": "critical",
        "description": "Required customer_id became nullable (20 empty values) and unexpected column order_channel was added.",
        "primary_table": "orders",
        "tables": ["orders"],
        "expected_rows": len(orders),
        "actual_rows": len(schema_orders),
        "issues": ["NOT NULL violation on customer_id (20 rows)", "Unexpected column added: order_channel"],
    })

    # Scenario 5: Invalid values (negative quantity / price)
    bad_items = []
    for idx, it in enumerate(order_items):
        row = dict(it)
        if idx in (2, 17, 41, 88, 130):
            row["quantity"] = -abs(int(row["quantity"]))
        if idx in (5, 29, 77, 112):
            row["price"] = -abs(float(row["price"]))
        bad_items.append(row)
    write_csv(
        SCENARIOS_DIR / "invalid_values" / "order_items.csv",
        ["order_item_id", "order_id", "product_id", "seller_id", "quantity", "price"],
        bad_items,
    )
    write_json(SCENARIOS_DIR / "invalid_values" / "manifest.json", {
        "id": "invalid_values",
        "name": "Invalid Values",
        "severity": "warning",
        "description": "Order items contain negative quantities (5 rows) and negative unit prices (4 rows).",
        "primary_table": "order_items",
        "tables": ["order_items"],
        "expected_rows": len(order_items),
        "actual_rows": len(bad_items),
        "issues": ["Negative quantity detected (5 rows)", "Negative unit price detected (4 rows)"],
    })

    # Scenario 6: Pipeline failure (truncated payments + execution log)
    failed_payments = payments[:45]
    write_csv(
        SCENARIOS_DIR / "pipeline_failure" / "payments.csv",
        ["payment_id", "order_id", "payment_type", "payment_value", "payment_status"],
        failed_payments,
    )
    write_json(SCENARIOS_DIR / "pipeline_failure" / "execution_log.json", {
        "pipeline_id": "PIPE-PAYMENTS-INGEST",
        "batch_id": "BATCH-PAY-FAIL-001",
        "status": "FAILED",
        "started_at": (BASE_TIME - timedelta(minutes=12)).isoformat().replace("+00:00", "Z"),
        "ended_at": (BASE_TIME - timedelta(minutes=9)).isoformat().replace("+00:00", "Z"),
        "expected_count": len(payments),
        "received_count": len(failed_payments),
        "error_code": "UPSTREAM_TIMEOUT",
        "message": "Payment ingestion job aborted after 45/200 rows due to connection timeout.",
    })
    write_json(SCENARIOS_DIR / "pipeline_failure" / "manifest.json", {
        "id": "pipeline_failure",
        "name": "Pipeline Failure",
        "severity": "critical",
        "description": "Payments ingestion job failed mid-run due to upstream timeout, leaving only 45 of 200 records.",
        "primary_table": "payments",
        "tables": ["payments"],
        "expected_rows": len(payments),
        "actual_rows": len(failed_payments),
        "issues": ["Job PIPE-PAYMENTS-INGEST exited with UPSTREAM_TIMEOUT", "155 payment rows missing"],
    })

    print(f"Generated baseline + 6 scenario datasets in {BASE_DIR}")


if __name__ == "__main__":
    generate()
