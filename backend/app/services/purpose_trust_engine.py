"""Policy-based Purpose-Aware Trust Assessment engine.

Evaluates whether an asset is suitable for a specific business purpose without
hardcoding asset-specific if/else branches. Advisory only — never claims to
technically block downstream publication.
"""

from dataclasses import dataclass

from app.models.operations import ReconciliationRecord
from app.schemas.trust import TrustAssetAssessmentRead


@dataclass(frozen=True)
class PurposePolicy:
    key: str
    label: str
    description: str
    min_health_for_recommended: float
    min_health_for_caution: float
    blocks_on_upstream_failed: bool
    blocks_on_upstream_warning: bool
    blocks_on_reconciliation_mismatch: bool
    allows_insufficient_reconciliation_as_caution: bool
    supports_verified_historical_snapshot: bool


PURPOSE_POLICIES: dict[str, PurposePolicy] = {
    "daily_revenue_reporting": PurposePolicy(
        key="daily_revenue_reporting",
        label="Daily Revenue Reporting",
        description="Publishing current-day revenue metrics to operational & business stakeholders.",
        min_health_for_recommended=80.0,
        min_health_for_caution=65.0,
        blocks_on_upstream_failed=True,
        blocks_on_upstream_warning=False,
        blocks_on_reconciliation_mismatch=True,
        allows_insufficient_reconciliation_as_caution=False,
        supports_verified_historical_snapshot=False,
    ),
    "financial_reconciliation": PurposePolicy(
        key="financial_reconciliation",
        label="Financial Reconciliation",
        description="Reconciling orders, settlements, and ledger totals requiring verified completeness.",
        min_health_for_recommended=90.0,
        min_health_for_caution=75.0,
        blocks_on_upstream_failed=True,
        blocks_on_upstream_warning=True,
        blocks_on_reconciliation_mismatch=True,
        allows_insufficient_reconciliation_as_caution=False,
        supports_verified_historical_snapshot=False,
    ),
    "executive_reporting": PurposePolicy(
        key="executive_reporting",
        label="Executive Reporting",
        description="Board and leadership KPI decks requiring high confidence and clear caveats.",
        min_health_for_recommended=85.0,
        min_health_for_caution=70.0,
        blocks_on_upstream_failed=True,
        blocks_on_upstream_warning=True,
        blocks_on_reconciliation_mismatch=True,
        allows_insufficient_reconciliation_as_caution=False,
        supports_verified_historical_snapshot=False,
    ),
    "exploratory_analysis": PurposePolicy(
        key="exploratory_analysis",
        label="Exploratory Data Analysis",
        description="Ad-hoc analyst investigation where incomplete or degraded data may still offer clues.",
        min_health_for_recommended=80.0,
        min_health_for_caution=30.0,
        blocks_on_upstream_failed=False,
        blocks_on_upstream_warning=False,
        blocks_on_reconciliation_mismatch=False,
        allows_insufficient_reconciliation_as_caution=True,
        supports_verified_historical_snapshot=False,
    ),
    "historical_trend_analysis": PurposePolicy(
        key="historical_trend_analysis",
        label="Historical Trend Analysis",
        description="Multi-week or multi-month comparisons using verified unaffected historical snapshots.",
        min_health_for_recommended=80.0,
        min_health_for_caution=55.0,
        blocks_on_upstream_failed=False,
        blocks_on_upstream_warning=False,
        blocks_on_reconciliation_mismatch=False,
        allows_insufficient_reconciliation_as_caution=False,
        supports_verified_historical_snapshot=True,
    ),
}

# Accept short aliases cleanly
PURPOSE_ALIASES = {
    "financial_reporting": "daily_revenue_reporting",
}


def resolve_purpose_policy(purpose: str) -> PurposePolicy | None:
    normalized = PURPOSE_ALIASES.get(purpose.strip().lower(), purpose.strip().lower())
    return PURPOSE_POLICIES.get(normalized)


def evaluate_purpose_assessment(
    assessment: TrustAssetAssessmentRead,
    purpose_key: str,
    reconciliation: ReconciliationRecord | None,
    upstream_reconciliation: ReconciliationRecord | None,
    reporting_period: str = "latest",
    verified_historical_snapshot: bool | None = None,
    has_open_governance_decision: str | None = None,
) -> dict:
    """Compute a transparent policy-based usage recommendation."""
    policy = resolve_purpose_policy(purpose_key)
    if policy is None:
        raise ValueError(f"Unsupported business purpose '{purpose_key}'.")

    reasons: list[str] = []
    upstream_risks: list[str] = []
    evidence: list[str] = []
    recommended_actions: list[str] = []
    limitations: list[str] = [
        "Advisory recommendation only — DataPulse does not technically block downstream queries or publication.",
        assessment.data_quality_scope_note,
        assessment.governance_approval_note,
    ]

    active_recon = reconciliation or upstream_reconciliation
    direct_failed = assessment.direct_monitoring_status == "failed"
    direct_warning = assessment.direct_monitoring_status == "warning"
    has_upstream_failed = any(
        adv.monitor_status == "failed" for adv in assessment.upstream_risk_advisories
    )
    has_upstream_warning = any(
        adv.monitor_status == "warning" for adv in assessment.upstream_risk_advisories
    )

    for adv in assessment.upstream_risk_advisories:
        upstream_risks.append(
            f"{adv.asset_name} (hop {adv.hop_distance}): {adv.monitor_status.upper()} on "
            f"{', '.join(adv.affected_signals)} via {adv.relationship_path}"
        )

    evidence.append(
        f"Asset health score: {assessment.overall_score}/{assessment.max_score} ({assessment.trust_status})"
    )
    evidence.append(f"Direct monitoring status: {assessment.direct_monitoring_status}")
    if active_recon is not None:
        scope_prefix = "Direct" if reconciliation is not None else "Upstream"
        evidence.append(
            f"{scope_prefix} reconciliation ({active_recon.batch_id}): "
            f"{active_recon.diagnosis_label} ({active_recon.status})"
        )
    if has_open_governance_decision:
        evidence.append(
            f"Latest related human governance decision: {has_open_governance_decision} "
            "(informational; independent of automated score)"
        )

    # Special handling for Historical Trend Analysis
    if policy.supports_verified_historical_snapshot and reporting_period != "latest":
        if verified_historical_snapshot is True:
            reasons.append(
                f"Selected historical period ('{reporting_period}') references a verified, "
                "unaffected snapshot outside the current active incident window."
            )
            if has_upstream_failed or direct_failed:
                reasons.append(
                    "Note: The latest live interval has an active issue, but it does not affect "
                    "this verified historical snapshot."
                )
            recommended_actions.append(
                "Pin queries or reports explicitly to the verified historical snapshot ID."
            )
            return {
                "asset_id": assessment.slug,
                "asset_name": assessment.name,
                "health_score": assessment.overall_score,
                "max_score": assessment.max_score,
                "trust_status": assessment.trust_status,
                "purpose": policy.key,
                "purpose_label": policy.label,
                "reporting_period": reporting_period,
                "recommendation": "RECOMMENDED_FOR_USE",
                "reasons": reasons,
                "upstream_risks": upstream_risks,
                "evidence": evidence,
                "recommended_actions": recommended_actions,
                "limitations": limitations,
                "advisory_only": True,
                "is_synthetic_dataset": assessment.is_synthetic,
            }
        reasons.append(
            f"Historical dependency verification is unavailable for period '{reporting_period}'. "
            "Cannot confirm the snapshot was unaffected by upstream anomalies."
        )
        recommended_actions.append(
            "Verify snapshot batch ID and historical reconciliation before citing trends."
        )
        return {
            "asset_id": assessment.slug,
            "asset_name": assessment.name,
            "health_score": assessment.overall_score,
            "max_score": assessment.max_score,
            "trust_status": assessment.trust_status,
            "purpose": policy.key,
            "purpose_label": policy.label,
            "reporting_period": reporting_period,
            "recommendation": "INSUFFICIENT_EVIDENCE",
            "reasons": reasons,
            "upstream_risks": upstream_risks,
            "evidence": evidence,
            "recommended_actions": recommended_actions,
            "limitations": limitations,
            "advisory_only": True,
            "is_synthetic_dataset": assessment.is_synthetic,
        }

    # Missing monitoring evidence check
    if not assessment.evidence_complete:
        reasons.append(
            f"Required monitoring evidence is incomplete ({', '.join(assessment.missing_evidence_dimensions)}). "
            "Missing evidence is treated as uncertainty rather than a confirmed failure."
        )
        recommended_actions.append("Configure and run missing freshness/volume checks before relying on this asset.")
        return {
            "asset_id": assessment.slug,
            "asset_name": assessment.name,
            "health_score": assessment.overall_score,
            "max_score": assessment.max_score,
            "trust_status": assessment.trust_status,
            "purpose": policy.key,
            "purpose_label": policy.label,
            "reporting_period": reporting_period,
            "recommendation": "INSUFFICIENT_EVIDENCE",
            "reasons": reasons,
            "upstream_risks": upstream_risks,
            "evidence": evidence,
            "recommended_actions": recommended_actions,
            "limitations": limitations,
            "advisory_only": True,
            "is_synthetic_dataset": assessment.is_synthetic,
        }

    recon_status = active_recon.status if active_recon is not None else None
    has_recon_mismatch = recon_status in {"mismatch", "content_mismatch", "unexpected_surplus"}
    has_recon_missing = recon_status in {"insufficient_evidence", "interval_mismatch"}
    has_business_decline = recon_status == "possible_business_decline"

    recommendation = "RECOMMENDED_FOR_USE"

    # Strict HOLD_FOR_REVIEW conditions driven purely by policy + evidence
    if direct_failed and policy.blocks_on_upstream_failed:
        recommendation = "HOLD_FOR_REVIEW"
        reasons.append(
            f"Direct monitoring on {assessment.name} has failed check(s), making it unsuitable "
            f"for {policy.label} until resolved."
        )
        recommended_actions.append("Investigate active monitoring failures and run pipeline recovery.")

    if has_upstream_failed and policy.blocks_on_upstream_failed:
        recommendation = "HOLD_FOR_REVIEW"
        reasons.append(
            f"Critical upstream dependency failure detected along lineage even though local "
            f"health score is {assessment.overall_score}/{assessment.max_score}. "
            f"Outputs for {policy.label} may be incomplete or stale."
        )
        recommended_actions.append(
            "Verify upstream ingestion batch completeness and re-run downstream refreshes before publishing."
        )

    if has_recon_mismatch and policy.blocks_on_reconciliation_mismatch:
        recommendation = "HOLD_FOR_REVIEW"
        reasons.append(
            f"Reconciliation flagged '{active_recon.diagnosis_label}' ({active_recon.explanation})"
        )
        recommended_actions.append("Reconcile the affected batch against the source system before sign-off.")

    if has_upstream_warning and policy.blocks_on_upstream_warning and recommendation != "HOLD_FOR_REVIEW":
        recommendation = "HOLD_FOR_REVIEW"
        reasons.append(
            f"Policy for {policy.label} holds publication when upstream dependencies have active warnings."
        )
        recommended_actions.append("Confirm whether upstream warnings affect the current reporting interval.")

    # INSUFFICIENT_EVIDENCE when reconciliation is unavailable for strict purposes
    if (
        has_recon_missing
        and not policy.allows_insufficient_reconciliation_as_caution
        and recommendation == "RECOMMENDED_FOR_USE"
    ):
        recommendation = "INSUFFICIENT_EVIDENCE"
        reasons.append(
            "Source-to-destination reconciliation evidence is unavailable for this batch, "
            f"so completeness cannot be confirmed for {policy.label}."
        )
        recommended_actions.append("Restore source record count visibility and re-evaluate reconciliation.")

    # USE_WITH_CAUTION conditions
    if recommendation == "RECOMMENDED_FOR_USE":
        if has_business_decline:
            recommendation = "USE_WITH_CAUTION"
            reasons.append(
                "Source and destination counts match (no ingestion mismatch detected), but volume "
                "is well below baseline. Confirm genuine business decline with stakeholders."
            )
            recommended_actions.append("Flag the unusual volume change to business owners alongside the report.")
        elif direct_warning or has_upstream_warning or has_upstream_failed or has_recon_mismatch:
            recommendation = "USE_WITH_CAUTION"
            reasons.append(
                f"Active monitoring warnings or upstream anomalies exist, though {policy.label} "
                "allows cautious inspection for diagnostic purposes."
            )
            recommended_actions.append(
                "Clearly annotate findings with active caveats; do not treat incomplete totals as final."
            )
        elif has_recon_missing and policy.allows_insufficient_reconciliation_as_caution:
            recommendation = "USE_WITH_CAUTION"
            reasons.append(
                "Source reconciliation count is unavailable, so exploratory findings should note "
                "completeness uncertainty."
            )
        elif assessment.overall_score < policy.min_health_for_recommended:
            recommendation = (
                "USE_WITH_CAUTION"
                if assessment.overall_score >= policy.min_health_for_caution
                else "HOLD_FOR_REVIEW"
            )
            reasons.append(
                f"Health score {assessment.overall_score}/{assessment.max_score} is below the "
                f"{policy.min_health_for_recommended:g} target for {policy.label}."
            )

    if policy.supports_verified_historical_snapshot and reporting_period == "latest":
        if has_upstream_failed or direct_failed or has_recon_mismatch:
            recommendation = "USE_WITH_CAUTION"
            reasons.append(
                "The latest interval is affected by active anomalies. Switch to a verified "
                "historical snapshot for reliable trend comparison."
            )
            recommended_actions.append("Select 'Verified Historical Snapshot' to compare unaffected periods.")

    if not reasons:
        reasons.append(
            f"All current freshness, volume, and lineage checks satisfy {policy.label} "
            f"policy requirements (score {assessment.overall_score}/{assessment.max_score})."
        )
        recommended_actions.append("Proceed with standard review; note that Governance Approval remains manual.")

    return {
        "asset_id": assessment.slug,
        "asset_name": assessment.name,
        "health_score": assessment.overall_score,
        "max_score": assessment.max_score,
        "trust_status": assessment.trust_status,
        "purpose": policy.key,
        "purpose_label": policy.label,
        "reporting_period": reporting_period,
        "recommendation": recommendation,
        "reasons": reasons,
        "upstream_risks": upstream_risks,
        "evidence": evidence,
        "recommended_actions": recommended_actions,
        "limitations": limitations,
        "advisory_only": True,
        "is_synthetic_dataset": assessment.is_synthetic,
    }
