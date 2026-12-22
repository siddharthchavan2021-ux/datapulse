"""Deterministic, idempotent automated governance finding generator.

Reuses existing PostgreSQL assets, lineage, observability checks, RCA rankings,
and Trust Center assessments without modifying any of those tables or overwriting
existing human review decisions.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.asset import AssetLineage, DataAsset
from app.models.governance import GovernanceFinding
from app.models.observability import MonitoringCheckResult
from app.services.rca_engine import build_rca_investigations
from app.services.trust_engine import DEFAULT_TRUST_CONFIG, evaluate_trust_assessments


def generate_governance_findings(db: Session) -> dict[str, int]:
    """Create missing automated governance findings idempotently.

    Existing findings and all human review decisions are strictly preserved.
    """
    assets = db.scalars(
        select(DataAsset).options(selectinload(DataAsset.columns)).order_by(DataAsset.name)
    ).all()
    edges = db.scalars(select(AssetLineage).order_by(AssetLineage.id)).all()
    results = db.scalars(
        select(MonitoringCheckResult).order_by(
            MonitoringCheckResult.detected_at.desc(), MonitoringCheckResult.id.desc()
        )
    ).all()

    if not assets:
        return {"created_findings": 0, "total_findings": 0}

    assets_by_slug = {asset.slug: asset for asset in assets}
    existing_keys = set(db.scalars(select(GovernanceFinding.finding_key)).all())

    _trust_summary, trust_assessments = evaluate_trust_assessments(
        assets, edges, results, DEFAULT_TRUST_CONFIG
    )
    trust_by_slug = {item.slug: item for item in trust_assessments}

    investigations = build_rca_investigations(assets, edges, results)
    rca_by_top_slug = {inv.incident.top_candidate_slug: inv for inv in investigations}

    candidates: list[dict] = []

    # 1. Operational Incident findings derived from active RCA investigations
    for inv in investigations:
        top = inv.candidates[0]
        asset = assets_by_slug.get(top.asset_slug)
        if asset is None:
            continue
        failed_checks = [
            ev
            for ev in inv.evidence
            if ev.asset_slug == top.asset_slug and ev.status == "failed"
        ]
        # Snapshot latest distinct failed signal values for concise evidence review
        latest_signals = {}
        for ev in failed_checks:
            latest_signals[ev.signal_type] = {
                "status": ev.status,
                "expected": f"{ev.expected_value:g} {ev.expected_unit}",
                "observed": f"{ev.observed_value:g} {ev.expected_unit}",
                "deviation_pct": ev.deviation_pct,
                "detected_at": ev.detected_at.isoformat(),
            }
        candidates.append(
            {
                "finding_key": f"operational-incident:{top.asset_slug}",
                "asset_id": asset.id,
                "category": "operational_incident",
                "severity": "critical" if inv.incident.severity == "critical" else "warning",
                "title": f"Review active incident on {top.asset_name}",
                "explanation": (
                    f"Automated suggestion derived from synthetic observability & RCA evidence: "
                    f"{top.asset_name} is ranked #1 plausible origin "
                    f"({top.plausibility_score}/100, {top.confidence_label}) with "
                    f"{top.failed_signal_count} failed and {top.warning_signal_count} warning "
                    "latest signal(s). Lineage ranking does not prove causation."
                ),
                "evidence_snapshot": {
                    "incident_id": inv.incident.incident_id,
                    "plausibility_score": top.plausibility_score,
                    "confidence_label": top.confidence_label,
                    "first_detected_at": inv.incident.detected_at.isoformat(),
                    "latest_failed_signals": latest_signals,
                    "observed_downstream": inv.impact.observed_issue_slugs,
                    "potentially_affected": inv.impact.potentially_affected_slugs,
                    "note": "Synthetic demo evidence only — verify pipeline logs before action.",
                },
                "suggested_action": (
                    f"Inspect ingestion pipeline logs and batch retries for {top.asset_name}; "
                    "confirm whether to approve an incident remediation ticket or flag for further review."
                ),
                "source_modules": ["discovery", "lineage", "observability", "rca"],
            }
        )

    # 2. Trust threshold & upstream risk advisory findings derived from Trust Center
    for assessment in trust_assessments:
        asset = assets_by_slug.get(assessment.slug)
        if asset is None:
            continue

        if assessment.trust_status == "Low Trust":
            candidates.append(
                {
                    "finding_key": f"trust-threshold:{assessment.slug}",
                    "asset_id": asset.id,
                    "category": "trust_threshold",
                    "severity": "critical",
                    "title": f"Low Trust assessment review for {assessment.name}",
                    "explanation": (
                        f"Automated suggestion: {assessment.name} scored "
                        f"{assessment.overall_score}/{assessment.max_score} (Low Trust), "
                        f"below the {DEFAULT_TRUST_CONFIG.needs_attention_threshold:g} threshold. "
                        "A human steward should decide whether to add a downstream usage caveat."
                    ),
                    "evidence_snapshot": {
                        "overall_score": assessment.overall_score,
                        "trust_status": assessment.trust_status,
                        "direct_monitoring_status": assessment.direct_monitoring_status,
                        "governance_approval_status": assessment.governance_approval_status,
                        "dimensions": {
                            d.key: f"{d.score}/{d.max_score} ({d.evidence_status})"
                            for d in assessment.dimensions
                        },
                        "data_quality_scope_note": assessment.data_quality_scope_note,
                    },
                    "suggested_action": (
                        f"Record a stewardship decision confirming whether {assessment.name} "
                        "should remain restricted from executive KPI consumption until checks recover."
                    ),
                    "source_modules": ["discovery", "observability", "trust"],
                }
            )
        elif assessment.has_upstream_advisory:
            is_direct_warning = assessment.direct_monitoring_status in {"warning", "failed"}
            severity = "warning" if is_direct_warning else "info"
            key_prefix = "upstream-risk" if is_direct_warning else "upstream-advisory"
            title = (
                f"Upstream risk & freshness warning on {assessment.name}"
                if is_direct_warning
                else f"Acknowledge transitive upstream advisory for {assessment.name}"
            )
            explanation = (
                f"Automated suggestion: {assessment.name} has direct monitoring status "
                f"'{assessment.direct_monitoring_status}' and trust score "
                f"{assessment.overall_score}/{assessment.max_score} ({assessment.trust_status}), "
                f"with {len(assessment.upstream_risk_advisories)} upstream lineage risk advisory(ies). "
                "Human review does not change trust scores or monitoring results."
            )
            rca_ref = rca_by_top_slug.get(assessment.slug)
            candidates.append(
                {
                    "finding_key": f"{key_prefix}:{assessment.slug}",
                    "asset_id": asset.id,
                    "category": "upstream_risk_advisory",
                    "severity": severity,
                    "title": title,
                    "explanation": explanation,
                    "evidence_snapshot": {
                        "overall_score": assessment.overall_score,
                        "trust_status": assessment.trust_status,
                        "direct_monitoring_status": assessment.direct_monitoring_status,
                        "upstream_advisories": [
                            {
                                "asset": adv.asset_name,
                                "hop_distance": adv.hop_distance,
                                "status": adv.monitor_status,
                                "path": adv.relationship_path,
                            }
                            for adv in assessment.upstream_risk_advisories
                        ],
                        "has_direct_rca_origin": rca_ref is not None,
                        "note": "Correlation via lineage only — does not prove causation.",
                    },
                    "suggested_action": (
                        f"Review downstream impact paths for {assessment.name} and document whether "
                        "stakeholders should be notified of upstream risk prior to the next refresh."
                    ),
                    "source_modules": ["discovery", "lineage", "observability", "rca", "trust"],
                }
            )

    created = 0
    for spec in candidates:
        if spec["finding_key"] in existing_keys:
            continue
        db.add(
            GovernanceFinding(
                finding_key=spec["finding_key"],
                asset_id=spec["asset_id"],
                category=spec["category"],
                severity=spec["severity"],
                title=spec["title"],
                explanation=spec["explanation"],
                evidence_snapshot=spec["evidence_snapshot"],
                suggested_action=spec["suggested_action"],
                source_modules=spec["source_modules"],
                current_status="pending",
                is_automated_suggestion=True,
                is_synthetic=True,
            )
        )
        existing_keys.add(spec["finding_key"])
        created += 1

    db.commit()
    total = len(db.scalars(select(GovernanceFinding.id)).all())
    # Keep unused reference check clean without altering trust_by_slug
    _ = trust_by_slug
    return {"created_findings": created, "total_findings": total}
