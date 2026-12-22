"""Centralized live dashboard summary service reading directly from PostgreSQL."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.asset import AssetLineage, DataAsset
from app.models.governance import GovernanceDecision, GovernanceFinding
from app.models.observability import MonitorConfig, MonitoringCheckResult
from app.models.operations import IncidentOccurrence, ReconciliationRecord
from app.services.simulation_service import ensure_operations_initialized, get_simulation_status
from app.services.trust_engine import DEFAULT_TRUST_CONFIG, evaluate_trust_assessments


def build_dashboard_summary(db: Session) -> dict:
    ensure_operations_initialized(db)

    assets = db.scalars(
        select(DataAsset).options(selectinload(DataAsset.columns)).order_by(DataAsset.name)
    ).all()
    edges = db.scalars(select(AssetLineage).order_by(AssetLineage.id)).all()
    configs = db.scalars(select(MonitorConfig)).all()
    results = db.scalars(
        select(MonitoringCheckResult).order_by(
            MonitoringCheckResult.detected_at.desc(), MonitoringCheckResult.id.desc()
        )
    ).all()
    findings = db.scalars(
        select(GovernanceFinding).options(selectinload(GovernanceFinding.decisions))
    ).all()
    decisions = db.scalars(
        select(GovernanceDecision)
        .order_by(GovernanceDecision.decided_at.desc(), GovernanceDecision.id.desc())
        .limit(6)
    ).all()
    incidents = db.scalars(
        select(IncidentOccurrence)
        .order_by(IncidentOccurrence.is_active.desc(), IncidentOccurrence.detected_at.desc())
        .limit(6)
    ).all()
    latest_recons = db.scalars(
        select(ReconciliationRecord)
        .where(ReconciliationRecord.is_latest.is_(True))
        .order_by(ReconciliationRecord.reconciled_at.desc())
    ).all()

    assets_by_id = {a.id: a for a in assets}
    findings_by_id = {f.id: f for f in findings}

    # Latest monitoring check per config_id
    latest_by_config: dict[int, MonitoringCheckResult] = {}
    for row in results:
        if row.config_id not in latest_by_config:
            latest_by_config[row.config_id] = row

    latest_checks = list(latest_by_config.values())
    failed_checks = sum(1 for c in latest_checks if c.status == "failed")
    warning_checks = sum(1 for c in latest_checks if c.status == "warning")
    healthy_checks = sum(1 for c in latest_checks if c.status == "healthy")

    trust_summary, trust_items = evaluate_trust_assessments(
        assets, edges, results, DEFAULT_TRUST_CONFIG
    )

    active_incidents_count = sum(
        1 for inc in db.scalars(select(IncidentOccurrence).where(IncidentOccurrence.is_active.is_(True))).all()
    )
    pending_reviews = sum(1 for f in findings if f.current_status == "pending")

    critical_assets = [
        {
            "slug": item.slug,
            "name": item.name,
            "domain": item.domain,
            "overall_score": item.overall_score,
            "trust_status": item.trust_status,
            "direct_monitoring_status": item.direct_monitoring_status,
            "has_upstream_advisory": item.has_upstream_advisory,
        }
        for item in trust_items
        if item.trust_status != "Trusted" or item.has_upstream_advisory
    ][:5]

    recent_incidents = [
        {
            "incident_code": inc.incident_code,
            "title": inc.title,
            "severity": inc.severity,
            "status": inc.status,
            "is_active": inc.is_active,
            "simulation_mode": inc.simulation_mode,
            "originating_asset_slug": assets_by_id[inc.originating_asset_id].slug
            if inc.originating_asset_id in assets_by_id
            else "",
            "detected_at": inc.detected_at,
            "resolved_at": inc.resolved_at,
            "affected_count": len(inc.affected_asset_slugs or []),
        }
        for inc in incidents
    ]

    recent_decisions = []
    for d in decisions:
        f = findings_by_id.get(d.finding_id)
        asset_obj = assets_by_id.get(f.asset_id) if f else None
        recent_decisions.append(
            {
                "id": d.id,
                "finding_id": d.finding_id,
                "finding_title": f.title if f else f"Finding #{d.finding_id}",
                "asset_slug": asset_obj.slug if asset_obj else "",
                "asset_name": asset_obj.name if asset_obj else "",
                "decision": d.decision,
                "reviewer_name": d.reviewer_name,
                "decided_at": d.decided_at,
            }
        )

    recon_overview = [
        {
            "batch_id": r.batch_id,
            "destination_slug": assets_by_id[r.destination_asset_id].slug
            if r.destination_asset_id in assets_by_id
            else "",
            "destination_name": assets_by_id[r.destination_asset_id].name
            if r.destination_asset_id in assets_by_id
            else "",
            "status": r.status,
            "diagnosis_label": r.diagnosis_label,
            "reconciliation_rate_pct": r.reconciliation_rate_pct,
            "discrepancy_count": r.discrepancy_count,
        }
        for r in latest_recons
    ][:5]

    return {
        "metrics": {
            "total_data_assets": len(assets),
            "trusted_assets": trust_summary.trusted_count,
            "assets_requiring_attention": trust_summary.needs_attention_count,
            "low_trust_assets": trust_summary.low_trust_count,
            "active_incidents": active_incidents_count,
            "failed_quality_checks": failed_checks,
            "warning_quality_checks": warning_checks,
            "healthy_quality_checks": healthy_checks,
            "total_quality_checks": len(configs),
            "pending_governance_reviews": pending_reviews,
            "average_trust_score": trust_summary.average_score,
        },
        "trust_distribution": {
            "trusted": trust_summary.trusted_count,
            "needs_attention": trust_summary.needs_attention_count,
            "low_trust": trust_summary.low_trust_count,
            "total": trust_summary.total_assets,
        },
        "monitoring_overview": {
            "healthy": healthy_checks,
            "warning": warning_checks,
            "failed": failed_checks,
            "total": len(latest_checks),
        },
        "simulation": get_simulation_status(db),
        "recent_incidents": recent_incidents,
        "critical_assets": critical_assets,
        "recent_decisions": recent_decisions,
        "reconciliation_overview": recon_overview,
        "refreshed_at": datetime.now(timezone.utc),
        "is_synthetic_demo": True,
    }
