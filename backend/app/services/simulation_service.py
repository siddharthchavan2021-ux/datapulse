"""Backend-persisted simulation, incident lifecycle, and recovery service.

All observations are evaluated through ``evaluate_check`` and
``evaluate_reconciliation`` — never hardcoded status strings. Recovery never
auto-approves governance findings, and repeated failure clicks never duplicate
an active incident.
"""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.seed_observability import (
    INTERVAL_BASE_UTC,
    SYNTHETIC_OBSERVATION_SERIES,
    evaluate_check,
)
from app.models.asset import AssetLineage, DataAsset
from app.models.governance import GovernanceFinding
from app.models.observability import MonitorConfig, MonitoringCheckResult
from app.models.operations import (
    IncidentOccurrence,
    IncidentTimelineEvent,
    ReconciliationRecord,
    SimulationState,
)
from app.services.governance_service import generate_governance_findings
from app.services.rca_engine import build_rca_investigations
from app.services.reconciliation_engine import ReconciliationInput, evaluate_reconciliation
from app.services.trust_engine import DEFAULT_TRUST_CONFIG, evaluate_trust_assessments

VALID_FAILURE_SCENARIOS = {"pipeline_failure", "business_decline", "source_unavailable"}

HEALTHY_OBSERVATIONS: dict[tuple[str, str], float] = {
    ("raw_orders", "freshness"): 11.0,
    ("raw_orders", "volume"): 12350.0,
    ("raw_customers", "freshness"): 39.0,
    ("raw_customers", "volume"): 858.0,
    ("raw_payments", "freshness"): 3.0,
    ("raw_payments", "volume"): 11920.0,
    ("stg_orders_enriched", "freshness"): 22.0,
    ("stg_orders_enriched", "volume"): 11810.0,
    ("daily_revenue_summary", "freshness"): 680.0,
    ("daily_revenue_summary", "volume"): 180.0,
}

PIPELINE_FAILURE_OBSERVATIONS: dict[tuple[str, str], float] = {
    **HEALTHY_OBSERVATIONS,
    ("raw_orders", "freshness"): 128.0,
    ("raw_orders", "volume"): 2150.0,
    ("stg_orders_enriched", "freshness"): 48.0,
    ("stg_orders_enriched", "volume"): 10980.0,
}

BUSINESS_DECLINE_OBSERVATIONS: dict[tuple[str, str], float] = {
    **HEALTHY_OBSERVATIONS,
    ("raw_orders", "freshness"): 12.0,
    ("raw_orders", "volume"): 2150.0,
}

SOURCE_UNAVAILABLE_OBSERVATIONS: dict[tuple[str, str], float] = {
    **HEALTHY_OBSERVATIONS,
    ("raw_orders", "freshness"): 95.0,
    ("raw_orders", "volume"): 2150.0,
    ("stg_orders_enriched", "freshness"): 46.0,
}


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _record_reconciliation(
    db: Session,
    *,
    batch_id: str,
    pipeline_run_id: str,
    reporting_interval: str,
    source_reporting_interval: str,
    source_label: str,
    destination_asset: DataAsset,
    source_asset: DataAsset | None,
    historical_baseline_count: float | None,
    source_record_count: float | None,
    destination_record_count: float | None,
    expected_destination_count: float | None,
    transformation_rule: str,
    scenario_tag: str,
    reconciled_at: datetime,
    duplicate_record_count: int = 0,
    source_total_amount: float | None = None,
    destination_total_amount: float | None = None,
) -> ReconciliationRecord:
    # Mark previous latest records for this destination as non-latest
    prev_rows = db.scalars(
        select(ReconciliationRecord).where(
            ReconciliationRecord.destination_asset_id == destination_asset.id,
            ReconciliationRecord.is_latest.is_(True),
        )
    ).all()
    for prev in prev_rows:
        prev.is_latest = False

    evaluation = evaluate_reconciliation(
        ReconciliationInput(
            source_label=source_label,
            destination_label=destination_asset.name,
            reporting_interval=reporting_interval,
            source_reporting_interval=source_reporting_interval,
            source_record_count=source_record_count,
            destination_record_count=destination_record_count,
            expected_destination_count=expected_destination_count,
            historical_baseline_count=historical_baseline_count,
            transformation_rule=transformation_rule,
            duplicate_record_count=duplicate_record_count,
            source_total_amount=source_total_amount,
            destination_total_amount=destination_total_amount,
        )
    )
    record = ReconciliationRecord(
        batch_id=batch_id,
        pipeline_run_id=pipeline_run_id,
        reporting_interval=reporting_interval,
        source_reporting_interval=source_reporting_interval,
        source_asset_id=source_asset.id if source_asset else None,
        source_label=source_label,
        destination_asset_id=destination_asset.id,
        historical_baseline_count=historical_baseline_count,
        source_record_count=source_record_count,
        expected_destination_count=evaluation.expected_destination_count,
        destination_record_count=destination_record_count,
        duplicate_record_count=duplicate_record_count,
        source_total_amount=source_total_amount,
        destination_total_amount=destination_total_amount,
        transformation_rule=transformation_rule,
        discrepancy_count=evaluation.discrepancy_count,
        reconciliation_rate_pct=evaluation.reconciliation_rate_pct,
        amount_discrepancy=evaluation.amount_discrepancy,
        status=evaluation.status,
        diagnosis_label=evaluation.diagnosis_label,
        explanation=evaluation.explanation,
        scenario_tag=scenario_tag,
        is_latest=True,
        is_synthetic=True,
        reconciled_at=reconciled_at,
    )
    db.add(record)
    db.flush()
    return record


def _snapshot_rca_and_trust(db: Session) -> tuple[list[dict], dict, str]:
    assets = db.scalars(
        select(DataAsset).options(selectinload(DataAsset.columns)).order_by(DataAsset.name)
    ).all()
    edges = db.scalars(select(AssetLineage).order_by(AssetLineage.id)).all()
    results = db.scalars(
        select(MonitoringCheckResult).order_by(
            MonitoringCheckResult.detected_at.desc(), MonitoringCheckResult.id.desc()
        )
    ).all()

    investigations = build_rca_investigations(assets, edges, results)
    _trust_summary, assessments = evaluate_trust_assessments(
        assets, edges, results, DEFAULT_TRUST_CONFIG
    )
    trust_snapshot = {
        a.slug: {"score": a.overall_score, "status": a.trust_status}
        for a in assessments
    }

    if not investigations:
        return [], {"trust_snapshot": trust_snapshot}, "none"

    inv = investigations[0]
    candidates_snap = [
        {
            "rank": c.rank,
            "asset_slug": c.asset_slug,
            "asset_name": c.asset_name,
            "plausibility_score": c.plausibility_score,
            "confidence_label": c.confidence_label,
            "rationale": c.rationale,
        }
        for c in inv.candidates
    ]
    evidence_snap = {
        "observed_issues": inv.impact.observed_issue_slugs,
        "potentially_affected": inv.impact.potentially_affected_slugs,
        "trust_snapshot": trust_snapshot,
        "latest_signal_count": inv.incident.observed_signal_count,
    }
    return candidates_snap, evidence_snap, inv.incident.severity


def _insert_observations(
    db: Session,
    *,
    run_key: str,
    observed_map: dict[tuple[str, str], float],
    detected_at: datetime,
    scenario_tag: str,
    is_injected_issue_fn,
) -> None:
    assets_by_id = {a.id: a for a in db.scalars(select(DataAsset)).all()}
    configs = db.scalars(select(MonitorConfig).order_by(MonitorConfig.id)).all()
    for cfg in configs:
        asset = assets_by_id.get(cfg.asset_id)
        if not asset:
            continue
        obs_val = observed_map.get((asset.slug, cfg.signal_type))
        if obs_val is None:
            continue
        status, deviation_pct, explanation = evaluate_check(cfg, obs_val, asset.name)
        is_injected = bool(is_injected_issue_fn(asset.slug, cfg.signal_type, status))
        if is_injected:
            explanation = f"[Simulated scenario: {scenario_tag}] {explanation}"
        db.add(
            MonitoringCheckResult(
                asset_id=asset.id,
                config_id=cfg.id,
                run_key=run_key,
                signal_type=cfg.signal_type,
                status=status,
                expected_value=cfg.expected_value,
                observed_value=obs_val,
                expected_unit=cfg.expected_unit,
                deviation_pct=deviation_pct,
                explanation=explanation,
                scenario_tag=scenario_tag if status != "healthy" else "normal",
                is_injected_issue=is_injected,
                is_synthetic=True,
                detected_at=detected_at,
            )
        )
    db.flush()


def _create_governance_finding_for_incident(
    db: Session,
    *,
    incident: IncidentOccurrence,
    origin_asset: DataAsset,
    recon: ReconciliationRecord,
    candidates_snap: list[dict],
) -> None:
    finding_key = f"incident-review:{incident.incident_code}"
    existing = db.scalars(
        select(GovernanceFinding).where(GovernanceFinding.finding_key == finding_key)
    ).first()
    if existing is not None:
        return

    top_info = candidates_snap[0] if candidates_snap else {}
    db.add(
        GovernanceFinding(
            finding_key=finding_key,
            asset_id=origin_asset.id,
            incident_occurrence_id=incident.id,
            category="operational_incident",
            severity="critical" if incident.severity == "critical" else "warning",
            title=f"[{incident.incident_code}] {incident.title}",
            explanation=(
                f"Automated suggestion linked to incident {incident.incident_code} "
                f"(mode: {incident.simulation_mode}). Reconciliation status: "
                f"{recon.diagnosis_label}. Top plausible origin: "
                f"{top_info.get('asset_name', origin_asset.name)}. "
                "Human review is independent of incident recovery."
            ),
            evidence_snapshot={
                "incident_code": incident.incident_code,
                "batch_id": incident.batch_id,
                "simulation_mode": incident.simulation_mode,
                "reconciliation_status": recon.status,
                "reconciliation_diagnosis": recon.diagnosis_label,
                "reconciliation_rate_pct": recon.reconciliation_rate_pct,
                "discrepancy_count": recon.discrepancy_count,
                "note": "Synthetic demo evidence — verify logs before finalizing.",
            },
            suggested_action=(
                f"Review batch {incident.batch_id} reconciliation ({recon.diagnosis_label}) "
                f"and confirm remediation steps for {origin_asset.name}."
            ),
            source_modules=["discovery", "lineage", "observability", "rca", "trust"],
            current_status="pending",
            is_automated_suggestion=True,
            is_synthetic=True,
        )
    )
    db.flush()


def ensure_operations_initialized(db: Session) -> SimulationState:
    """Idempotently initialize simulation state, baseline reconciliation, and INC-0001."""
    assets_by_slug = {a.slug: a for a in db.scalars(select(DataAsset)).all()}
    state = db.get(SimulationState, 1)

    if state is None:
        state = SimulationState(
            id=1,
            mode="pipeline_failure",
            active_batch_id="BATCH-SEED-001",
            active_incident_code="INC-0001",
            run_sequence=1,
            incident_sequence=1,
            summary_note="Seeded baseline demo state showing raw_orders freshness & volume failure.",
        )
        db.add(state)
        db.flush()

    raw_orders = assets_by_slug.get("raw_orders")
    raw_customers = assets_by_slug.get("raw_customers")
    raw_payments = assets_by_slug.get("raw_payments")

    # Seed baseline reconciliation records once if empty
    existing_recon = db.scalars(select(ReconciliationRecord.id).limit(1)).first()
    orders_recon: ReconciliationRecord | None = None
    if existing_recon is None and raw_orders is not None:
        seed_ts = INTERVAL_BASE_UTC + timedelta(minutes=45)
        orders_recon = _record_reconciliation(
            db,
            batch_id="BATCH-SEED-001",
            pipeline_run_id="RUN-SEED-ORDERS-004",
            reporting_interval="2026-12-20 11:00-11:45 UTC",
            source_reporting_interval="2026-12-20 11:00-11:45 UTC",
            source_label="PostgreSQL Orders OLTP",
            destination_asset=raw_orders,
            source_asset=None,
            historical_baseline_count=12400.0,
            source_record_count=12400.0,
            destination_record_count=2150.0,
            expected_destination_count=12400.0,
            transformation_rule="1:1 CDC ingestion copy (no filtering)",
            scenario_tag="seed_pipeline_failure",
            reconciled_at=seed_ts,
            source_total_amount=984200.0,
            destination_total_amount=171350.0,
        )
        if raw_customers is not None:
            _record_reconciliation(
                db,
                batch_id="BATCH-SEED-001",
                pipeline_run_id="RUN-SEED-CUST-004",
                reporting_interval="2026-12-20 11:00-11:45 UTC",
                source_reporting_interval="2026-12-20 11:00-11:45 UTC",
                source_label="Salesforce CRM Sync",
                destination_asset=raw_customers,
                source_asset=None,
                historical_baseline_count=850.0,
                source_record_count=855.0,
                destination_record_count=855.0,
                expected_destination_count=855.0,
                transformation_rule="1:1 hourly upsert snapshot",
                scenario_tag="normal",
                reconciled_at=seed_ts,
            )
        if raw_payments is not None:
            _record_reconciliation(
                db,
                batch_id="BATCH-SEED-001",
                pipeline_run_id="RUN-SEED-PAY-004",
                reporting_interval="2026-12-20 11:00-11:45 UTC",
                source_reporting_interval="2026-12-20 11:00-11:45 UTC",
                source_label="Stripe Webhook Pipeline",
                destination_asset=raw_payments,
                source_asset=None,
                historical_baseline_count=11900.0,
                source_record_count=11790.0,
                destination_record_count=11790.0,
                expected_destination_count=11790.0,
                transformation_rule="1:1 webhook event capture",
                scenario_tag="normal",
                reconciled_at=seed_ts,
            )
        stg = assets_by_slug.get("stg_orders_enriched")
        if stg is not None and raw_orders is not None:
            _record_reconciliation(
                db,
                batch_id="BATCH-SEED-PREV-000",
                pipeline_run_id="RUN-SEED-STG-000",
                reporting_interval="2026-12-20 10:00-10:45 UTC",
                source_reporting_interval="2026-12-20 10:00-10:45 UTC",
                source_label="raw_orders (pre-incident verified)",
                destination_asset=stg,
                source_asset=raw_orders,
                historical_baseline_count=12400.0,
                source_record_count=12400.0,
                expected_destination_count=12000.0,
                destination_record_count=12000.0,
                transformation_rule="Exclude cancelled & test orders (~400 expected filtered)",
                scenario_tag="legitimate_filter_example",
                reconciled_at=INTERVAL_BASE_UTC - timedelta(minutes=15),
            )
    else:
        orders_recon = db.scalars(
            select(ReconciliationRecord)
            .where(ReconciliationRecord.batch_id == "BATCH-SEED-001")
            .order_by(ReconciliationRecord.id.asc())
        ).first()

    # Create initial INC-0001 occurrence matching seeded failure snapshot
    existing_inc = db.scalars(
        select(IncidentOccurrence).where(IncidentOccurrence.incident_code == "INC-0001")
    ).first()
    if existing_inc is None and raw_orders is not None:
        candidates_snap, evidence_snap, severity = _snapshot_rca_and_trust(db)
        recon_snap = (
            {
                "batch_id": orders_recon.batch_id,
                "status": orders_recon.status,
                "diagnosis_label": orders_recon.diagnosis_label,
                "source_record_count": orders_recon.source_record_count,
                "destination_record_count": orders_recon.destination_record_count,
                "discrepancy_count": orders_recon.discrepancy_count,
                "reconciliation_rate_pct": orders_recon.reconciliation_rate_pct,
            }
            if orders_recon is not None
            else None
        )
        inc = IncidentOccurrence(
            incident_code="INC-0001",
            incident_type="pipeline_failure",
            title="Unexpected reduction in raw_orders ingestion",
            originating_asset_id=raw_orders.id,
            severity=severity if severity != "none" else "critical",
            status="OPEN",
            simulation_mode="pipeline_failure",
            batch_id="BATCH-SEED-001",
            is_active=True,
            affected_asset_slugs=["raw_orders", "stg_orders_enriched"],
            ranked_candidates_snapshot=candidates_snap,
            evidence_snapshot=evidence_snap,
            reconciliation_summary=recon_snap,
            detected_at=INTERVAL_BASE_UTC + timedelta(minutes=15),
            is_synthetic=True,
        )
        db.add(inc)
        db.flush()

        events = [
            ("normal", "Baseline normal operation", "raw_orders refreshed within SLA (11 min lag, 12,320 rows).", INTERVAL_BASE_UTC),
            ("warning", "Freshness & volume warning detected", "raw_orders lag reached 26 min; volume dropped to 9,300 rows.", INTERVAL_BASE_UTC + timedelta(minutes=15)),
            ("incident_created", "Incident INC-0001 opened", "Correlated freshness and volume anomalies grouped into INC-0001.", INTERVAL_BASE_UTC + timedelta(minutes=30)),
            ("reconciliation", "Source-to-destination mismatch", "Source: 12,400 records vs. Destination: 2,150 (17.34% reconciled).", INTERVAL_BASE_UTC + timedelta(minutes=45)),
            ("rca_ranked", "Plausible origin ranked", "raw_orders ranked #1 plausible origin via deterministic 4-factor scoring (not proven causation).", INTERVAL_BASE_UTC + timedelta(minutes=46)),
            ("trust_updated", "Trust assessments updated", "raw_orders: Low Trust (45/100); stg_orders_enriched: Needs Attention (75/100).", INTERVAL_BASE_UTC + timedelta(minutes=47)),
        ]
        for etype, title, detail, ts in events:
            db.add(
                IncidentTimelineEvent(
                    incident_id=inc.id,
                    event_type=etype,
                    title=title,
                    detail=detail,
                    occurred_at=ts,
                )
            )
        existing_inc = inc

    # Link existing seeded governance findings to INC-0001 if unlinked
    if existing_inc is not None:
        unlinked = db.scalars(
            select(GovernanceFinding).where(
                GovernanceFinding.incident_occurrence_id.is_(None),
                GovernanceFinding.finding_key.in_(
                    [
                        "operational-incident:raw_orders",
                        "trust-threshold:raw_orders",
                        "upstream-risk:stg_orders_enriched",
                    ]
                ),
            )
        ).all()
        for f in unlinked:
            f.incident_occurrence_id = existing_inc.id

    db.commit()
    return state


def get_simulation_status(db: Session) -> dict:
    state = ensure_operations_initialized(db)
    active_inc = None
    if state.active_incident_code:
        active_inc = db.scalars(
            select(IncidentOccurrence).where(
                IncidentOccurrence.incident_code == state.active_incident_code
            )
        ).first()
    return {
        "mode": state.mode,
        "active_batch_id": state.active_batch_id,
        "active_incident_code": state.active_incident_code,
        "active_incident_status": active_inc.status if active_inc else None,
        "run_sequence": state.run_sequence,
        "incident_sequence": state.incident_sequence,
        "summary_note": state.summary_note,
        "updated_at": state.updated_at,
        "is_synthetic_demo": True,
    }


def _close_active_incidents(
    db: Session,
    *,
    now: datetime,
    reason_title: str,
    reason_detail: str,
) -> list[IncidentOccurrence]:
    active_list = db.scalars(
        select(IncidentOccurrence).where(IncidentOccurrence.is_active.is_(True))
    ).all()
    for inc in active_list:
        inc.status = "RESOLVED"
        inc.is_active = False
        inc.resolved_at = now
        db.add(
            IncidentTimelineEvent(
                incident_id=inc.id,
                event_type="incident_resolved",
                title=reason_title,
                detail=reason_detail,
                occurred_at=now,
            )
        )
    return list(active_list)


def simulate_normal_operation(db: Session) -> dict:
    state = ensure_operations_initialized(db)
    assets_by_slug = {a.slug: a for a in db.scalars(select(DataAsset)).all()}
    now = _now_utc()

    state.run_sequence += 1
    run_key = f"sim-run-{state.run_sequence}-normal"
    batch_id = f"BATCH-NORM-{state.run_sequence:03d}"

    _insert_observations(
        db,
        run_key=run_key,
        observed_map=HEALTHY_OBSERVATIONS,
        detected_at=now,
        scenario_tag="normal",
        is_injected_issue_fn=lambda _s, _t, _st: False,
    )

    raw_orders = assets_by_slug.get("raw_orders")
    if raw_orders is not None:
        _record_reconciliation(
            db,
            batch_id=batch_id,
            pipeline_run_id=f"RUN-NORM-{state.run_sequence:03d}",
            reporting_interval=f"{now.strftime('%Y-%m-%d %H:%M UTC')} (simulated)",
            source_reporting_interval=f"{now.strftime('%Y-%m-%d %H:%M UTC')} (simulated)",
            source_label="PostgreSQL Orders OLTP",
            destination_asset=raw_orders,
            source_asset=None,
            historical_baseline_count=12400.0,
            source_record_count=12350.0,
            destination_record_count=12350.0,
            expected_destination_count=12350.0,
            transformation_rule="1:1 CDC ingestion copy (no filtering)",
            scenario_tag="normal",
            reconciled_at=now,
            source_total_amount=981100.0,
            destination_total_amount=981100.0,
        )

    _close_active_incidents(
        db,
        now=now,
        reason_title="Transitioned to Normal Operation",
        reason_detail=(
            f"Simulated normal healthy batch {batch_id} verified. "
            "Governance decisions remain unchanged."
        ),
    )

    state.mode = "normal"
    state.active_batch_id = batch_id
    state.active_incident_code = None
    state.summary_note = (
        f"Normal operation active ({batch_id}). All 10 synthetic monitors within tolerance."
    )
    db.commit()
    return {
        "action": "normal",
        "already_active": False,
        "status": get_simulation_status(db),
        "incident_code": None,
        "message": "Normal operation restored. All synthetic monitors evaluated as Healthy.",
    }


def simulate_failure_scenario(db: Session, scenario: str = "pipeline_failure") -> dict:
    if scenario not in VALID_FAILURE_SCENARIOS:
        raise ValueError(
            f"Invalid scenario '{scenario}'. Choose from {sorted(VALID_FAILURE_SCENARIOS)}."
        )

    state = ensure_operations_initialized(db)
    # Idempotency: repeated failure clicks for the SAME active scenario do NOT duplicate!
    if state.mode == scenario and state.active_incident_code:
        existing = db.scalars(
            select(IncidentOccurrence).where(
                IncidentOccurrence.incident_code == state.active_incident_code,
                IncidentOccurrence.is_active.is_(True),
            )
        ).first()
        if existing is not None:
            return {
                "action": "failure",
                "already_active": True,
                "status": get_simulation_status(db),
                "incident_code": existing.incident_code,
                "message": (
                    f"Scenario '{scenario}' is already active as {existing.incident_code}. "
                    "No duplicate incident created."
                ),
            }

    now = _now_utc()
    _close_active_incidents(
        db,
        now=now - timedelta(seconds=1),
        reason_title="Superseded by new simulated scenario",
        reason_detail=f"Previous incident closed before starting scenario '{scenario}'.",
    )

    assets_by_slug = {a.slug: a for a in db.scalars(select(DataAsset)).all()}
    raw_orders = assets_by_slug.get("raw_orders")
    if raw_orders is None:
        raise ValueError("Required demo asset 'raw_orders' is missing from database.")

    state.run_sequence += 1
    state.incident_sequence += 1
    run_key = f"sim-run-{state.run_sequence}-{scenario}"
    batch_id = f"BATCH-SIM-{state.run_sequence:03d}"
    incident_code = f"INC-{state.incident_sequence:04d}"
    interval_label = f"{now.strftime('%Y-%m-%d %H:%M UTC')} (simulated)"

    if scenario == "pipeline_failure":
        obs_map = PIPELINE_FAILURE_OBSERVATIONS
        recon_source = 12400.0
        recon_dest = 2150.0
        recon_expected = 12400.0
        src_amt = 984200.0
        dst_amt = 171350.0
        inc_title = "Unexpected reduction in raw_orders ingestion"
        note = f"Simulated pipeline failure active ({batch_id}). Freshness lag 128 min; 17.34% reconciled."
    elif scenario == "business_decline":
        obs_map = BUSINESS_DECLINE_OBSERVATIONS
        recon_source = 2150.0
        recon_dest = 2150.0
        recon_expected = 2150.0
        src_amt = 171350.0
        dst_amt = 171350.0
        inc_title = "Order volume decline with matching source count"
        note = f"Simulated genuine source volume decline ({batch_id}). Source and destination both 2,150 (100% matched)."
    else:
        obs_map = SOURCE_UNAVAILABLE_OBSERVATIONS
        recon_source = None
        recon_dest = 2150.0
        recon_expected = None
        src_amt = None
        dst_amt = 171350.0
        inc_title = "Order anomaly with unavailable source reconciliation"
        note = f"Simulated anomaly with unavailable source evidence ({batch_id}). Cannot verify origin."

    _insert_observations(
        db,
        run_key=run_key,
        observed_map=obs_map,
        detected_at=now,
        scenario_tag=scenario,
        is_injected_issue_fn=lambda slug, _sig, st: slug in {"raw_orders", "stg_orders_enriched"}
        and st in {"warning", "failed"},
    )

    recon = _record_reconciliation(
        db,
        batch_id=batch_id,
        pipeline_run_id=f"RUN-SIM-{state.run_sequence:03d}",
        reporting_interval=interval_label,
        source_reporting_interval=interval_label,
        source_label="PostgreSQL Orders OLTP",
        destination_asset=raw_orders,
        source_asset=None,
        historical_baseline_count=12400.0,
        source_record_count=recon_source,
        destination_record_count=recon_dest,
        expected_destination_count=recon_expected,
        transformation_rule="1:1 CDC ingestion copy (no filtering)",
        scenario_tag=scenario,
        reconciled_at=now,
        source_total_amount=src_amt,
        destination_total_amount=dst_amt,
    )

    candidates_snap, evidence_snap, severity = _snapshot_rca_and_trust(db)
    affected = (
        ["raw_orders", "stg_orders_enriched"]
        if scenario in {"pipeline_failure", "source_unavailable"}
        else ["raw_orders"]
    )
    inc = IncidentOccurrence(
        incident_code=incident_code,
        incident_type=scenario,
        title=inc_title,
        originating_asset_id=raw_orders.id,
        severity=severity if severity != "none" else "critical",
        status="OPEN",
        simulation_mode=scenario,
        batch_id=batch_id,
        is_active=True,
        affected_asset_slugs=affected,
        ranked_candidates_snapshot=candidates_snap,
        evidence_snapshot=evidence_snap,
        reconciliation_summary={
            "batch_id": recon.batch_id,
            "status": recon.status,
            "diagnosis_label": recon.diagnosis_label,
            "source_record_count": recon.source_record_count,
            "destination_record_count": recon.destination_record_count,
            "discrepancy_count": recon.discrepancy_count,
            "reconciliation_rate_pct": recon.reconciliation_rate_pct,
        },
        detected_at=now,
        is_synthetic=True,
    )
    db.add(inc)
    db.flush()

    db.add_all(
        [
            IncidentTimelineEvent(
                incident_id=inc.id,
                event_type="incident_created",
                title=f"Incident {incident_code} opened ({scenario})",
                detail=note,
                occurred_at=now,
            ),
            IncidentTimelineEvent(
                incident_id=inc.id,
                event_type="reconciliation",
                title=f"Reconciliation: {recon.diagnosis_label}",
                detail=recon.explanation,
                occurred_at=now + timedelta(seconds=1),
            ),
            IncidentTimelineEvent(
                incident_id=inc.id,
                event_type="trust_updated",
                title="Trust & purpose recommendations recalculated",
                detail=(
                    f"Trust Center updated dynamically for batch {batch_id}. "
                    "A new governance review finding was created."
                ),
                occurred_at=now + timedelta(seconds=2),
            ),
        ]
    )

    _create_governance_finding_for_incident(
        db,
        incident=inc,
        origin_asset=raw_orders,
        recon=recon,
        candidates_snap=candidates_snap,
    )

    state.mode = scenario
    state.active_batch_id = batch_id
    state.active_incident_code = incident_code
    state.summary_note = note
    db.commit()

    return {
        "action": "failure",
        "already_active": False,
        "status": get_simulation_status(db),
        "incident_code": incident_code,
        "message": f"Simulated '{scenario}' as {incident_code} ({batch_id}).",
    }


def recover_pipeline(db: Session) -> dict:
    state = ensure_operations_initialized(db)
    now = _now_utc()
    assets_by_slug = {a.slug: a for a in db.scalars(select(DataAsset)).all()}

    state.run_sequence += 1
    run_key = f"sim-run-{state.run_sequence}-recovered"
    batch_id = f"BATCH-REC-{state.run_sequence:03d}"

    _insert_observations(
        db,
        run_key=run_key,
        observed_map=HEALTHY_OBSERVATIONS,
        detected_at=now,
        scenario_tag="recovered",
        is_injected_issue_fn=lambda _s, _t, _st: False,
    )

    raw_orders = assets_by_slug.get("raw_orders")
    if raw_orders is not None:
        _record_reconciliation(
            db,
            batch_id=batch_id,
            pipeline_run_id=f"RUN-REC-{state.run_sequence:03d}",
            reporting_interval=f"{now.strftime('%Y-%m-%d %H:%M UTC')} (recovered)",
            source_reporting_interval=f"{now.strftime('%Y-%m-%d %H:%M UTC')} (recovered)",
            source_label="PostgreSQL Orders OLTP",
            destination_asset=raw_orders,
            source_asset=None,
            historical_baseline_count=12400.0,
            source_record_count=12350.0,
            destination_record_count=12350.0,
            expected_destination_count=12350.0,
            transformation_rule="1:1 CDC ingestion copy (no filtering)",
            scenario_tag="recovered",
            reconciled_at=now,
            source_total_amount=981100.0,
            destination_total_amount=981100.0,
        )

    active_incidents = db.scalars(
        select(IncidentOccurrence).where(IncidentOccurrence.is_active.is_(True))
    ).all()
    resolved_codes = []
    for inc in active_incidents:
        inc.status = "RECOVERING"
        db.add(
            IncidentTimelineEvent(
                incident_id=inc.id,
                event_type="recovery_started",
                title="Pipeline recovery initiated",
                detail=f"Fresh ingestion batch {batch_id} succeeded (12,350 rows, 11 min lag).",
                occurred_at=now,
            )
        )
        db.add(
            IncidentTimelineEvent(
                incident_id=inc.id,
                event_type="downstream_verified",
                title="Downstream assets verified healthy",
                detail="stg_orders_enriched and daily_revenue_summary checks returned Healthy.",
                occurred_at=now + timedelta(seconds=1),
            )
        )
        inc.status = "RESOLVED"
        inc.is_active = False
        inc.resolved_at = now + timedelta(seconds=2)
        db.add(
            IncidentTimelineEvent(
                incident_id=inc.id,
                event_type="incident_resolved",
                title=f"Incident {inc.incident_code} resolved",
                detail=(
                    "Monitoring health restored. Historical incident evidence and any prior "
                    "human governance decisions are preserved (recovery does not auto-approve)."
                ),
                occurred_at=now + timedelta(seconds=2),
            )
        )
        resolved_codes.append(inc.incident_code)

    state.mode = "recovered"
    state.active_batch_id = batch_id
    state.active_incident_code = None
    state.summary_note = (
        f"Pipeline recovered ({batch_id}). All checks healthy; governance decisions preserved."
    )
    db.commit()

    return {
        "action": "recover",
        "already_active": False,
        "status": get_simulation_status(db),
        "resolved_incidents": resolved_codes,
        "message": (
            f"Pipeline recovered with batch {batch_id}. "
            f"Resolved {len(resolved_codes)} active incident(s); governance decisions preserved."
        ),
    }


def reset_demo_state(db: Session, *, confirm: bool) -> dict:
    """Safely reset synthetic simulation artifacts back to the seeded demo baseline."""
    if not confirm:
        raise ValueError("Confirmation required (confirm=true) before resetting demo state.")

    # Delete ONLY synthetic simulation runs (never touches non-synthetic records)
    sim_checks = db.scalars(
        select(MonitoringCheckResult).where(
            MonitoringCheckResult.is_synthetic.is_(True),
            MonitoringCheckResult.run_key.like("sim-run-%"),
        )
    ).all()
    for row in sim_checks:
        db.delete(row)

    # Delete ONLY simulated reconciliation batches beyond baseline seed
    sim_recons = db.scalars(
        select(ReconciliationRecord).where(
            ReconciliationRecord.is_synthetic.is_(True),
            ~ReconciliationRecord.batch_id.in_(["BATCH-SEED-001", "BATCH-SEED-PREV-000"]),
        )
    ).all()
    for rec in sim_recons:
        db.delete(rec)

    # Restore baseline latest flags
    seed_recons = db.scalars(
        select(ReconciliationRecord).where(
            ReconciliationRecord.batch_id == "BATCH-SEED-001"
        )
    ).all()
    for rec in seed_recons:
        rec.is_latest = True

    # Delete simulated governance findings tied to extra incidents (> INC-0001)
    extra_findings = db.scalars(
        select(GovernanceFinding).where(
            GovernanceFinding.is_synthetic.is_(True),
            GovernanceFinding.finding_key.like("incident-review:INC-%"),
        )
    ).all()
    for f in extra_findings:
        db.delete(f)

    # Delete simulated incidents other than INC-0001
    extra_incs = db.scalars(
        select(IncidentOccurrence).where(
            IncidentOccurrence.is_synthetic.is_(True),
            IncidentOccurrence.incident_code != "INC-0001",
        )
    ).all()
    for inc in extra_incs:
        db.delete(inc)

    # Restore INC-0001 back to OPEN baseline without wiping any human decisions
    inc1 = db.scalars(
        select(IncidentOccurrence).where(IncidentOccurrence.incident_code == "INC-0001")
    ).first()
    if inc1 is not None:
        inc1.status = "OPEN"
        inc1.is_active = True
        inc1.resolved_at = None

    state = db.get(SimulationState, 1)
    if state is not None:
        state.mode = "pipeline_failure"
        state.active_batch_id = "BATCH-SEED-001"
        state.active_incident_code = "INC-0001"
        state.run_sequence = 1
        state.incident_sequence = 1
        state.summary_note = (
            "Demo reset to reproducible baseline (INC-0001 active on raw_orders)."
        )

    db.commit()
    # Ensure baseline seed rows exist (idempotent)
    _ = SYNTHETIC_OBSERVATION_SERIES
    generate_governance_findings(db)
    ensure_operations_initialized(db)

    return {
        "action": "reset",
        "already_active": False,
        "status": get_simulation_status(db),
        "incident_code": "INC-0001",
        "message": "Demo state reset to baseline (INC-0001). Non-synthetic records untouched.",
    }
