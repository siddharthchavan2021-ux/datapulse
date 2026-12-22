"""Deterministic, idempotent synthetic observability monitoring seed and evaluators.

All statuses (healthy, warning, failed) are derived strictly from configurable
thresholds via ``evaluate_freshness`` and ``evaluate_volume``.
"""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import Base, SessionLocal, engine
from app.models.asset import DataAsset
from app.models.observability import MonitorConfig, MonitoringCheckResult

# Fixed UTC anchor keeps the 4 seeded intervals strictly chronological and
# reproducible across restarts without duplicating or drifting rows.
INTERVAL_BASE_UTC = datetime(2026, 12, 20, 11, 0, 0, tzinfo=timezone.utc)
MONITORING_INTERVALS: list[tuple[str, datetime]] = [
    ("seed-obs-t-3", INTERVAL_BASE_UTC),
    ("seed-obs-t-2", INTERVAL_BASE_UTC + timedelta(minutes=15)),
    ("seed-obs-t-1", INTERVAL_BASE_UTC + timedelta(minutes=30)),
    ("seed-obs-latest", INTERVAL_BASE_UTC + timedelta(minutes=45)),
]


def evaluate_freshness(
    observed_lag_minutes: float,
    expected_sla_minutes: float,
    warning_threshold_minutes: float,
    failure_threshold_minutes: float,
    asset_name: str,
) -> tuple[str, float, str]:
    """Classify freshness lag strictly against configured minute thresholds."""
    deviation_pct = round(
        ((observed_lag_minutes - expected_sla_minutes) / expected_sla_minutes) * 100.0, 1
    )
    if observed_lag_minutes >= failure_threshold_minutes:
        return (
            "failed",
            deviation_pct,
            (
                f"{asset_name} lag is {observed_lag_minutes:g} min, exceeding the "
                f"failure threshold of {failure_threshold_minutes:g} min "
                f"(expected SLA ≤ {expected_sla_minutes:g} min)."
            ),
        )
    if observed_lag_minutes >= warning_threshold_minutes:
        return (
            "warning",
            deviation_pct,
            (
                f"{asset_name} lag is {observed_lag_minutes:g} min, exceeding the "
                f"warning threshold of {warning_threshold_minutes:g} min "
                f"(failure threshold {failure_threshold_minutes:g} min; "
                f"expected SLA ≤ {expected_sla_minutes:g} min)."
            ),
        )
    if observed_lag_minutes > expected_sla_minutes:
        return (
            "healthy",
            deviation_pct,
            (
                f"{asset_name} lag is {observed_lag_minutes:g} min — slightly above target "
                f"SLA of {expected_sla_minutes:g} min, but below the warning threshold "
                f"of {warning_threshold_minutes:g} min."
            ),
        )
    return (
        "healthy",
        deviation_pct,
        (
            f"{asset_name} refreshed within SLA ({observed_lag_minutes:g} min lag "
            f"vs. expected ≤ {expected_sla_minutes:g} min)."
        ),
    )


def evaluate_volume(
    observed_rows: float,
    expected_rows: float,
    warning_drop_pct: float,
    failure_drop_pct: float,
    asset_name: str,
) -> tuple[str, float, str]:
    """Classify row volume drift strictly against configured % drop thresholds."""
    deviation_pct = round(((observed_rows - expected_rows) / expected_rows) * 100.0, 1)
    drop_pct = max(0.0, -deviation_pct)

    if drop_pct >= failure_drop_pct:
        return (
            "failed",
            deviation_pct,
            (
                f"{asset_name} volume dropped to {observed_rows:,.0f} rows "
                f"({deviation_pct:+.1f}% vs. {expected_rows:,.0f} baseline), breaching "
                f"the {failure_drop_pct:g}% failure drop threshold."
            ),
        )
    if drop_pct >= warning_drop_pct:
        return (
            "warning",
            deviation_pct,
            (
                f"{asset_name} volume is {observed_rows:,.0f} rows "
                f"({deviation_pct:+.1f}% vs. {expected_rows:,.0f} baseline), crossing "
                f"the {warning_drop_pct:g}% warning threshold."
            ),
        )
    return (
        "healthy",
        deviation_pct,
        (
            f"{asset_name} volume is {observed_rows:,.0f} rows "
            f"({deviation_pct:+.1f}% vs. {expected_rows:,.0f} baseline), within "
            f"configured tolerance (< {warning_drop_pct:g}% drop)."
        ),
    )


def evaluate_check(
    config: MonitorConfig,
    observed_value: float,
    asset_name: str,
) -> tuple[str, float, str]:
    if config.signal_type == "freshness":
        return evaluate_freshness(
            observed_lag_minutes=observed_value,
            expected_sla_minutes=config.expected_value,
            warning_threshold_minutes=config.warning_threshold,
            failure_threshold_minutes=config.failure_threshold,
            asset_name=asset_name,
        )
    return evaluate_volume(
        observed_rows=observed_value,
        expected_rows=config.expected_value,
        warning_drop_pct=config.warning_threshold,
        failure_drop_pct=config.failure_threshold,
        asset_name=asset_name,
    )


# Configurable synthetic monitor rules mapped to the 5 existing assets' update frequencies.
SYNTHETIC_MONITOR_CONFIGS: dict[str, list[dict]] = {
    "raw_orders": [
        {
            "signal_type": "freshness",
            "expected_value": 15.0,
            "expected_unit": "minutes",
            "warning_threshold": 20.0,
            "failure_threshold": 45.0,
            "description": "Derived from raw_orders update frequency: Every 15 minutes.",
        },
        {
            "signal_type": "volume",
            "expected_value": 12400.0,
            "expected_unit": "rows",
            "warning_threshold": 20.0,
            "failure_threshold": 50.0,
            "description": "Synthetic hourly batch row baseline; warning ≥20% drop, failure ≥50% drop.",
        },
    ],
    "raw_customers": [
        {
            "signal_type": "freshness",
            "expected_value": 60.0,
            "expected_unit": "minutes",
            "warning_threshold": 75.0,
            "failure_threshold": 120.0,
            "description": "Derived from raw_customers update frequency: Hourly.",
        },
        {
            "signal_type": "volume",
            "expected_value": 850.0,
            "expected_unit": "rows",
            "warning_threshold": 25.0,
            "failure_threshold": 50.0,
            "description": "Synthetic hourly CRM upsert baseline; warning ≥25% drop, failure ≥50% drop.",
        },
    ],
    "raw_payments": [
        {
            "signal_type": "freshness",
            "expected_value": 5.0,
            "expected_unit": "minutes",
            "warning_threshold": 10.0,
            "failure_threshold": 20.0,
            "description": "Derived from raw_payments update frequency: Every 5 minutes.",
        },
        {
            "signal_type": "volume",
            "expected_value": 11900.0,
            "expected_unit": "rows",
            "warning_threshold": 20.0,
            "failure_threshold": 50.0,
            "description": "Synthetic payment webhook batch baseline; warning ≥20% drop, failure ≥50% drop.",
        },
    ],
    "stg_orders_enriched": [
        {
            "signal_type": "freshness",
            "expected_value": 30.0,
            "expected_unit": "minutes",
            "warning_threshold": 40.0,
            "failure_threshold": 75.0,
            "description": "Derived from stg_orders_enriched update frequency: Every 30 minutes.",
        },
        {
            "signal_type": "volume",
            "expected_value": 11850.0,
            "expected_unit": "rows",
            "warning_threshold": 20.0,
            "failure_threshold": 45.0,
            "description": "Synthetic enriched order view row baseline; warning ≥20% drop, failure ≥45% drop.",
        },
    ],
    "daily_revenue_summary": [
        {
            "signal_type": "freshness",
            "expected_value": 1440.0,
            "expected_unit": "minutes",
            "warning_threshold": 1560.0,
            "failure_threshold": 1800.0,
            "description": "Derived from daily_revenue_summary update frequency: Daily at 06:00 IST.",
        },
        {
            "signal_type": "volume",
            "expected_value": 180.0,
            "expected_unit": "rows",
            "warning_threshold": 15.0,
            "failure_threshold": 40.0,
            "description": "Synthetic regional daily summary partition count baseline.",
        },
    ],
}

# Four chronological synthetic observations per (asset_slug, signal_type):
# tuple = (observed_value, scenario_tag, is_injected_issue)
# Notice how raw_orders progresses healthy -> warning -> failed -> failed,
# and stg_orders_enriched freshness drifts healthy -> healthy -> healthy -> warning.
SYNTHETIC_OBSERVATION_SERIES: dict[tuple[str, str], list[tuple[float, str, bool]]] = {
    ("raw_orders", "freshness"): [
        (11.0, "normal", False),
        (26.0, "injected_stale_orders", True),
        (68.0, "injected_stale_orders", True),
        (128.0, "injected_stale_orders", True),
    ],
    ("raw_orders", "volume"): [
        (12320.0, "normal", False),
        (9300.0, "injected_low_volume_orders", True),
        (4820.0, "injected_low_volume_orders", True),
        (2150.0, "injected_low_volume_orders", True),
    ],
    ("raw_customers", "freshness"): [
        (38.0, "normal", False),
        (42.0, "normal", False),
        (35.0, "normal", False),
        (41.0, "normal", False),
    ],
    ("raw_customers", "volume"): [
        (865.0, "normal", False),
        (842.0, "normal", False),
        (878.0, "normal", False),
        (855.0, "normal", False),
    ],
    ("raw_payments", "freshness"): [
        (3.0, "normal", False),
        (4.0, "normal", False),
        (3.5, "normal", False),
        (4.0, "normal", False),
    ],
    ("raw_payments", "volume"): [
        (12040.0, "normal", False),
        (11820.0, "normal", False),
        (11960.0, "normal", False),
        (11790.0, "normal", False),
    ],
    ("stg_orders_enriched", "freshness"): [
        (21.0, "normal", False),
        (24.0, "normal", False),
        (29.0, "normal", False),
        (48.0, "downstream_freshness_lag", True),
    ],
    ("stg_orders_enriched", "volume"): [
        (11780.0, "normal", False),
        (11690.0, "normal", False),
        (11540.0, "normal", False),
        (10980.0, "normal", False),
    ],
    ("daily_revenue_summary", "freshness"): [
        (690.0, "normal", False),
        (705.0, "normal", False),
        (720.0, "normal", False),
        (735.0, "normal", False),
    ],
    ("daily_revenue_summary", "volume"): [
        (180.0, "normal", False),
        (180.0, "normal", False),
        (180.0, "normal", False),
        (180.0, "normal", False),
    ],
}


def seed_synthetic_observability(db: Session) -> dict[str, int]:
    """Seed configurable monitor rules and 4 chronological check intervals idempotently."""
    assets_by_slug = {asset.slug: asset for asset in db.scalars(select(DataAsset)).all()}
    existing_configs = {
        (cfg.asset_id, cfg.signal_type): cfg
        for cfg in db.scalars(select(MonitorConfig)).all()
    }
    created_configs = 0
    created_results = 0

    for slug, config_specs in SYNTHETIC_MONITOR_CONFIGS.items():
        asset = assets_by_slug.get(slug)
        if asset is None:
            continue

        for spec in config_specs:
            cfg_key = (asset.id, spec["signal_type"])
            cfg = existing_configs.get(cfg_key)
            if cfg is None:
                cfg = MonitorConfig(
                    asset_id=asset.id,
                    signal_type=spec["signal_type"],
                    expected_value=spec["expected_value"],
                    expected_unit=spec["expected_unit"],
                    warning_threshold=spec["warning_threshold"],
                    failure_threshold=spec["failure_threshold"],
                    description=spec["description"],
                    is_synthetic=True,
                )
                db.add(cfg)
                db.flush()
                existing_configs[cfg_key] = cfg
                created_configs += 1

            existing_runs = set(
                db.scalars(
                    select(MonitoringCheckResult.run_key).where(
                        MonitoringCheckResult.config_id == cfg.id
                    )
                ).all()
            )
            series = SYNTHETIC_OBSERVATION_SERIES.get((slug, spec["signal_type"]), [])

            for (run_key, detected_at), (observed_value, scenario_tag, is_injected) in zip(
                MONITORING_INTERVALS, series, strict=False
            ):
                if run_key in existing_runs:
                    continue

                status, deviation_pct, explanation = evaluate_check(
                    config=cfg,
                    observed_value=observed_value,
                    asset_name=asset.name,
                )
                if is_injected:
                    explanation = f"[Synthetic injected scenario: {scenario_tag}] {explanation}"

                db.add(
                    MonitoringCheckResult(
                        asset_id=asset.id,
                        config_id=cfg.id,
                        run_key=run_key,
                        signal_type=cfg.signal_type,
                        status=status,
                        expected_value=cfg.expected_value,
                        observed_value=observed_value,
                        expected_unit=cfg.expected_unit,
                        deviation_pct=deviation_pct,
                        explanation=explanation,
                        scenario_tag=scenario_tag,
                        is_injected_issue=is_injected,
                        is_synthetic=True,
                        detected_at=detected_at,
                    )
                )
                created_results += 1

    db.commit()
    return {
        "created_configs": created_configs,
        "created_results": created_results,
        "total_configs": len(existing_configs),
        "total_results": db.query(MonitoringCheckResult).count(),
    }


def main() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        result = seed_synthetic_observability(db)
    print(
        f"Observability seed complete (synthetic demo data): "
        f"{result['created_configs']} configs added, "
        f"{result['created_results']} check results added, "
        f"{result['total_configs']} total configs, "
        f"{result['total_results']} total check results."
    )


if __name__ == "__main__":
    main()
