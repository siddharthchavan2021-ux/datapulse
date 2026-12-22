"""Deterministic, configurable, explainable Trust Center scoring engine.

Evaluates each asset strictly from existing PostgreSQL metadata, lineage edges,
and monitoring checks without inventing governance approvals or certifications.
"""

from collections import defaultdict, deque
from dataclasses import dataclass

from app.models.asset import AssetLineage, DataAsset
from app.models.observability import MonitoringCheckResult
from app.schemas.trust import (
    TrustAssetAssessmentRead,
    TrustDimensionRead,
    TrustEvidenceCheck,
    TrustScoringRulesRead,
    TrustSummaryRead,
    TrustUpstreamAdvisory,
)

DATA_QUALITY_SCOPE_NOTE = (
    "Volume monitoring is the only active data quality signal. "
    "Schema drift, null-ratio checks, and distribution validation are not implemented yet."
)

GOVERNANCE_APPROVAL_NOTE = (
    "No formal governance approval, steward certification, or policy sign-off has been "
    "recorded yet (Governance module pending). This dimension measures metadata "
    "completeness only."
)


@dataclass(frozen=True)
class TrustScoringConfig:
    freshness_max: float = 30.0
    data_quality_max: float = 25.0
    lineage_provenance_max: float = 25.0
    governance_metadata_max: float = 20.0
    trusted_threshold: float = 80.0
    needs_attention_threshold: float = 50.0

    @property
    def total_max(self) -> float:
        return (
            self.freshness_max
            + self.data_quality_max
            + self.lineage_provenance_max
            + self.governance_metadata_max
        )

    def to_rules_read(self) -> TrustScoringRulesRead:
        return TrustScoringRulesRead(
            freshness_max=self.freshness_max,
            data_quality_max=self.data_quality_max,
            lineage_provenance_max=self.lineage_provenance_max,
            governance_metadata_max=self.governance_metadata_max,
            total_max=self.total_max,
            trusted_threshold=self.trusted_threshold,
            needs_attention_threshold=self.needs_attention_threshold,
            data_quality_scope_note=DATA_QUALITY_SCOPE_NOTE,
            governance_scope_note=GOVERNANCE_APPROVAL_NOTE,
        )


DEFAULT_TRUST_CONFIG = TrustScoringConfig()


def _collect_upstream_paths(
    target_id: int,
    upstream_map: dict[int, list[tuple[int, str]]],
    assets_by_id: dict[int, DataAsset],
) -> list[tuple[int, int, str]]:
    """Return shortest-path upstream ancestors as (ancestor_id, hop_distance, path_text)."""
    found: list[tuple[int, int, str]] = []
    visited: set[int] = {target_id}
    queue: deque[tuple[int, int, list[int], list[str]]] = deque(
        [(target_id, 0, [target_id], [])]
    )

    while queue:
        curr_id, hop, node_path, rel_path = queue.popleft()
        for up_id, rel_type in sorted(
            upstream_map.get(curr_id, []),
            key=lambda item: assets_by_id[item[0]].name,
        ):
            if up_id in visited:
                continue
            visited.add(up_id)
            next_nodes = [up_id, *node_path]
            next_rels = [rel_type, *rel_path]
            path_text = (
                " → ".join(
                    f"{assets_by_id[next_nodes[i]].name} ({next_rels[i]})"
                    for i in range(len(next_rels))
                )
                + f" → {assets_by_id[next_nodes[-1]].name}"
            )
            found.append((up_id, hop + 1, path_text))
            queue.append((up_id, hop + 1, next_nodes, next_rels))

    found.sort(key=lambda item: (item[1], assets_by_id[item[0]].name))
    return found


def _evaluate_monitor_dimension(
    key: str,
    label: str,
    max_score: float,
    check: MonitoringCheckResult | None,
    caveat: str | None = None,
) -> TrustDimensionRead:
    if check is None:
        return TrustDimensionRead(
            key=key,
            label=label,
            score=0.0,
            max_score=max_score,
            evidence_status="missing_evidence",
            explanation=(
                f"No {label.lower()} monitor result exists yet. "
                "This is recorded as missing evidence — not as a failed check."
            ),
            caveat=caveat,
        )

    if check.status == "healthy":
        return TrustDimensionRead(
            key=key,
            label=label,
            score=round(max_score, 1),
            max_score=max_score,
            evidence_status="observed_healthy",
            explanation=(
                f"Latest {check.signal_type} check is healthy "
                f"(observed {check.observed_value:g} {check.expected_unit} vs. "
                f"expected {check.expected_value:g} {check.expected_unit})."
            ),
            caveat=caveat,
        )
    if check.status == "warning":
        return TrustDimensionRead(
            key=key,
            label=label,
            score=round(max_score * 0.5, 1),
            max_score=max_score,
            evidence_status="observed_warning",
            explanation=(
                f"Latest {check.signal_type} check is in warning state "
                f"(observed {check.observed_value:g} {check.expected_unit} vs. "
                f"expected {check.expected_value:g} {check.expected_unit})."
            ),
            caveat=caveat,
        )
    return TrustDimensionRead(
        key=key,
        label=label,
        score=0.0,
        max_score=max_score,
        evidence_status="observed_issue",
        explanation=(
            f"Latest {check.signal_type} check failed threshold validation "
            f"(observed {check.observed_value:g} {check.expected_unit} vs. "
            f"expected {check.expected_value:g} {check.expected_unit})."
        ),
        caveat=caveat,
    )


def _derive_direct_monitoring_status(
    freshness_check: MonitoringCheckResult | None,
    volume_check: MonitoringCheckResult | None,
) -> str:
    if freshness_check is None or volume_check is None:
        statuses = {c.status for c in [freshness_check, volume_check] if c is not None}
        if "failed" in statuses:
            return "failed"
        if "warning" in statuses:
            return "warning"
        return "incomplete"
    statuses = {freshness_check.status, volume_check.status}
    if "failed" in statuses:
        return "failed"
    if "warning" in statuses:
        return "warning"
    return "healthy"


def _classify_trust_status(
    score: float,
    evidence_complete: bool,
    config: TrustScoringConfig,
) -> str:
    if score < config.needs_attention_threshold:
        return "Low Trust"
    if not evidence_complete:
        return "Needs Attention"
    if score >= config.trusted_threshold:
        return "Trusted"
    return "Needs Attention"


def evaluate_trust_assessments(
    assets: list[DataAsset],
    raw_edges: list[AssetLineage],
    results: list[MonitoringCheckResult],
    config: TrustScoringConfig = DEFAULT_TRUST_CONFIG,
) -> tuple[TrustSummaryRead, list[TrustAssetAssessmentRead]]:
    """Compute explainable trust assessments for all assets from existing DB rows."""
    assets_by_id = {asset.id: asset for asset in assets}
    valid_edges = [
        edge
        for edge in raw_edges
        if edge.upstream_asset_id in assets_by_id and edge.downstream_asset_id in assets_by_id
    ]

    upstream_map: dict[int, list[tuple[int, str]]] = defaultdict(list)
    connected_ids: set[int] = set()
    for edge in valid_edges:
        upstream_map[edge.downstream_asset_id].append(
            (edge.upstream_asset_id, edge.relationship_type)
        )
        connected_ids.add(edge.upstream_asset_id)
        connected_ids.add(edge.downstream_asset_id)

    sorted_desc = sorted(results, key=lambda r: (r.detected_at, r.id), reverse=True)
    latest_by_config: dict[int, MonitoringCheckResult] = {}
    latest_by_asset_signal: dict[tuple[int, str], MonitoringCheckResult] = {}
    latest_by_asset: dict[int, list[MonitoringCheckResult]] = defaultdict(list)

    for row in sorted_desc:
        if row.asset_id not in assets_by_id:
            continue
        if row.config_id not in latest_by_config:
            latest_by_config[row.config_id] = row
            latest_by_asset_signal[(row.asset_id, row.signal_type)] = row
            latest_by_asset[row.asset_id].append(row)

    assessments: list[TrustAssetAssessmentRead] = []

    for asset in sorted(assets, key=lambda a: a.name):
        freshness_check = latest_by_asset_signal.get((asset.id, "freshness"))
        volume_check = latest_by_asset_signal.get((asset.id, "volume"))

        # Dimension 1: Freshness (max 30)
        freshness_dim = _evaluate_monitor_dimension(
            key="freshness",
            label="Freshness",
            max_score=config.freshness_max,
            check=freshness_check,
        )

        # Dimension 2: Data Quality — volume signal only (max 25)
        quality_dim = _evaluate_monitor_dimension(
            key="data_quality",
            label="Data Quality (Volume)",
            max_score=config.data_quality_max,
            check=volume_check,
            caveat=DATA_QUALITY_SCOPE_NOTE,
        )

        # Dimension 3: Lineage & Provenance (max 25)
        # Keep scale proportional to configured max_score
        lp_scale = config.lineage_provenance_max / 25.0
        source_pts = 10.0 * lp_scale if bool(asset.source_system and asset.source_system.strip()) else 0.0
        connected_pts = 5.0 * lp_scale if asset.id in connected_ids else 0.0

        upstream_ancestors = _collect_upstream_paths(asset.id, upstream_map, assets_by_id)
        advisories: list[TrustUpstreamAdvisory] = []
        has_direct_failed = False
        has_direct_warning = False
        has_transitive_anomaly = False

        for up_id, hop, path_text in upstream_ancestors:
            up_checks = latest_by_asset.get(up_id, [])
            bad_checks = [c for c in up_checks if c.status in {"failed", "warning"}]
            if not bad_checks:
                continue
            up_asset = assets_by_id[up_id]
            worst = "failed" if any(c.status == "failed" for c in bad_checks) else "warning"
            if hop == 1 and worst == "failed":
                has_direct_failed = True
            elif hop == 1 and worst == "warning":
                has_direct_warning = True
            else:
                has_transitive_anomaly = True
            advisories.append(
                TrustUpstreamAdvisory(
                    asset_slug=up_asset.slug,
                    asset_name=up_asset.name,
                    hop_distance=hop,
                    relationship_path=path_text,
                    monitor_status=worst,
                    affected_signals=sorted({c.signal_type for c in bad_checks}),
                    advisory_note=(
                        f"{'Direct' if hop == 1 else f'Transitive (hop {hop})'} upstream asset "
                        f"'{up_asset.name}' currently shows {worst} signal(s). "
                        "This risk advisory does not change direct check results or prove causation."
                    ),
                )
            )

        if has_direct_failed:
            upstream_health_pts = 0.0
            lp_status = "observed_issue"
            lp_detail = (
                "Direct upstream asset has an active failed check; provenance confidence reduced."
            )
        elif has_direct_warning or has_transitive_anomaly:
            upstream_health_pts = 5.0 * lp_scale
            lp_status = "observed_warning"
            lp_detail = (
                "Upstream dependency shows a warning or transitive anomaly; review upstream risk advisories."
            )
        elif asset.id not in connected_ids:
            upstream_health_pts = 0.0
            lp_status = "missing_evidence"
            lp_detail = (
                "No lineage relationships registered for this asset yet (missing lineage evidence)."
            )
        else:
            upstream_health_pts = 10.0 * lp_scale
            lp_status = "observed_healthy"
            lp_detail = (
                "Source system documented, lineage connected, and no upstream anomalies observed."
            )

        lineage_score = round(
            min(config.lineage_provenance_max, source_pts + connected_pts + upstream_health_pts),
            1,
        )
        lineage_dim = TrustDimensionRead(
            key="lineage_provenance",
            label="Lineage & Provenance",
            score=lineage_score,
            max_score=config.lineage_provenance_max,
            evidence_status=lp_status,
            explanation=(
                f"Source system (+{round(source_pts, 1):g}), lineage connectivity "
                f"(+{round(connected_pts, 1):g}), upstream health (+{round(upstream_health_pts, 1):g}). "
                f"{lp_detail}"
            ),
        )

        # Dimension 4: Governance & Ownership metadata ONLY (max 20) — zero fake approvals!
        gov_scale = config.governance_metadata_max / 20.0
        owner_pts = 6.0 * gov_scale if bool(asset.owner and asset.owner.strip()) else 0.0
        desc_pts = (
            5.0 * gov_scale
            if bool(asset.business_description and asset.business_description.strip())
            and bool(asset.technical_description and asset.technical_description.strip())
            else 0.0
        )
        cols_described = bool(asset.columns) and all(
            bool(col.description and col.description.strip()) for col in asset.columns
        )
        col_pts = 5.0 * gov_scale if cols_described else 0.0
        tag_pts = 4.0 * gov_scale if bool(asset.tags) else 0.0
        gov_score = round(
            min(config.governance_metadata_max, owner_pts + desc_pts + col_pts + tag_pts),
            1,
        )
        gov_missing = not (owner_pts and desc_pts and col_pts and tag_pts)
        gov_dim = TrustDimensionRead(
            key="governance_metadata",
            label="Governance & Ownership Metadata",
            score=gov_score,
            max_score=config.governance_metadata_max,
            evidence_status="missing_evidence" if gov_missing else "observed_healthy",
            explanation=(
                f"Owner (+{round(owner_pts, 1):g}), descriptions (+{round(desc_pts, 1):g}), "
                f"column documentation (+{round(col_pts, 1):g}), tags (+{round(tag_pts, 1):g}). "
                "Measures metadata completeness only — Governance Approval is Not Recorded."
            ),
            caveat=GOVERNANCE_APPROVAL_NOTE,
        )

        dimensions = [freshness_dim, quality_dim, lineage_dim, gov_dim]
        overall_score = round(sum(d.score for d in dimensions), 1)

        missing_dims = [d.label for d in dimensions if d.evidence_status == "missing_evidence"]
        observed_issue_dims = [
            d.label for d in dimensions if d.evidence_status in {"observed_issue", "observed_warning"}
        ]
        # Monitoring completeness requires both active signals (freshness + volume)
        monitoring_complete = (
            freshness_dim.evidence_status != "missing_evidence"
            and quality_dim.evidence_status != "missing_evidence"
        )
        direct_status = _derive_direct_monitoring_status(freshness_check, volume_check)
        trust_status = _classify_trust_status(overall_score, monitoring_complete, config)

        if trust_status == "Low Trust":
            status_explanation = (
                f"Score {overall_score:g}/{config.total_max:g} is below the "
                f"{config.needs_attention_threshold:g} threshold due to observed monitoring issue(s): "
                f"{', '.join(observed_issue_dims) if observed_issue_dims else 'none'}."
            )
        elif not monitoring_complete and overall_score >= config.trusted_threshold:
            status_explanation = (
                f"Score is {overall_score:g}/{config.total_max:g}, but status is capped at "
                f"Needs Attention because monitoring evidence is missing ({', '.join(missing_dims)}). "
                "Missing evidence is not classified as a failed check."
            )
        elif trust_status == "Needs Attention":
            reasons = []
            if observed_issue_dims:
                reasons.append(f"observed issue/warning in {', '.join(observed_issue_dims)}")
            if missing_dims:
                reasons.append(f"missing evidence in {', '.join(missing_dims)}")
            status_explanation = (
                f"Score {overall_score:g}/{config.total_max:g} falls in Needs Attention due to "
                f"{'; '.join(reasons) if reasons else 'partial score below Trusted threshold'}."
            )
        else:
            advisory_tail = (
                f" Separate upstream risk advisory exists ({len(advisories)} ancestor signal(s)); "
                "direct monitors remain healthy."
                if advisories
                else " Direct monitors are healthy and no upstream anomalies were observed."
            )
            status_explanation = (
                f"Score {overall_score:g}/{config.total_max:g} meets the "
                f"≥ {config.trusted_threshold:g} Trusted threshold with complete current signals."
                f"{advisory_tail} Formal governance approval is Not Recorded."
            )

        direct_checks = [
            TrustEvidenceCheck(
                signal_type=c.signal_type,
                status=c.status,
                expected_value=c.expected_value,
                observed_value=c.observed_value,
                expected_unit=c.expected_unit,
                deviation_pct=c.deviation_pct,
                detected_at=c.detected_at,
                is_injected_issue=c.is_injected_issue,
                is_synthetic=c.is_synthetic,
            )
            for c in sorted(latest_by_asset.get(asset.id, []), key=lambda r: r.signal_type)
        ]

        assessments.append(
            TrustAssetAssessmentRead(
                id=asset.id,
                slug=asset.slug,
                name=asset.name,
                schema_name=asset.schema_name,
                domain=asset.domain,
                asset_type=asset.asset_type,
                owner=asset.owner,
                source_system=asset.source_system,
                update_frequency=asset.update_frequency,
                overall_score=overall_score,
                max_score=config.total_max,
                trust_status=trust_status,
                status_explanation=status_explanation,
                direct_monitoring_status=direct_status,
                evidence_complete=monitoring_complete,
                missing_evidence_dimensions=missing_dims,
                observed_issue_dimensions=observed_issue_dims,
                governance_approval_status="not_recorded",
                governance_approval_label="Governance Approval: Not Recorded",
                governance_approval_note=GOVERNANCE_APPROVAL_NOTE,
                data_quality_scope_note=DATA_QUALITY_SCOPE_NOTE,
                has_upstream_advisory=len(advisories) > 0,
                upstream_risk_advisories=advisories,
                dimensions=dimensions,
                direct_checks=direct_checks,
                is_synthetic=asset.is_synthetic,
            )
        )

    # Sort lowest score first so risky datasets surface immediately
    assessments.sort(key=lambda item: (item.overall_score, item.name))

    total = len(assessments)
    avg_score = round(sum(a.overall_score for a in assessments) / total, 1) if total else 0.0
    summary = TrustSummaryRead(
        total_assets=total,
        average_score=avg_score,
        trusted_count=sum(1 for a in assessments if a.trust_status == "Trusted"),
        needs_attention_count=sum(1 for a in assessments if a.trust_status == "Needs Attention"),
        low_trust_count=sum(1 for a in assessments if a.trust_status == "Low Trust"),
        missing_evidence_count=sum(1 for a in assessments if not a.evidence_complete),
        assets_with_advisories_count=sum(1 for a in assessments if a.has_upstream_advisory),
    )

    return summary, assessments
