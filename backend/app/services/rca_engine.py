"""Deterministic, explainable Root Cause Analysis engine.

Reuses existing ``DataAsset``, ``AssetLineage``, ``MonitorConfig``, and
``MonitoringCheckResult`` rows without creating separate incidents or claiming
autonomous causal proof.
"""

from collections import defaultdict, deque
from datetime import datetime

from app.models.asset import AssetLineage, DataAsset
from app.models.observability import MonitoringCheckResult
from app.schemas.rca import (
    RcaCandidateRead,
    RcaDependencyPath,
    RcaEvidenceObservation,
    RcaFactorScore,
    RcaHealthyUpstreamCheck,
    RcaImpactEdge,
    RcaImpactNode,
    RcaImpactSummary,
    RcaIncidentDetailResponse,
    RcaIncidentSummary,
)

METHODOLOGY_NOTE = (
    "Deterministic 4-factor plausibility ranking (0-100 pts): "
    "Signal Severity (35), Upstream Position (25), Earliest Onset Timing (20), "
    "and Downstream Correlation & Deviation Magnitude (20). "
    "Derived solely from synthetic PostgreSQL monitoring records and lineage topology."
)

NON_CAUSATION_DISCLAIMER = (
    "Plausible origin ranking is correlation-based and does not prove root-cause causation. "
    "Always verify ingestion logs, job retries, and upstream code or schema changes before "
    "confirming a root cause. All metrics shown are synthetic demo data."
)

MAX_SEVERITY_SCORE = 35.0
MAX_UPSTREAM_SCORE = 25.0
MAX_TIMING_SCORE = 20.0
MAX_CORRELATION_SCORE = 20.0
TOTAL_MAX_SCORE = 100.0


def _derive_stage(upstream_count: int, downstream_count: int) -> str:
    if upstream_count == 0 and downstream_count > 0:
        return "source"
    if upstream_count > 0 and downstream_count == 0:
        return "consumer"
    if upstream_count == 0 and downstream_count == 0:
        return "standalone"
    return "transformation"


def _to_observation(
    row: MonitoringCheckResult, asset: DataAsset
) -> RcaEvidenceObservation:
    return RcaEvidenceObservation(
        id=row.id,
        asset_slug=asset.slug,
        asset_name=asset.name,
        signal_type=row.signal_type,
        status=row.status,
        expected_value=row.expected_value,
        observed_value=row.observed_value,
        expected_unit=row.expected_unit,
        deviation_pct=row.deviation_pct,
        explanation=row.explanation,
        scenario_tag=row.scenario_tag,
        is_injected_issue=row.is_injected_issue,
        is_synthetic=row.is_synthetic,
        run_key=row.run_key,
        detected_at=row.detected_at,
    )


def _worst_status(checks: list[MonitoringCheckResult]) -> str:
    if not checks:
        return "unmonitored"
    statuses = {c.status for c in checks}
    if "failed" in statuses:
        return "failed"
    if "warning" in statuses:
        return "warning"
    return "healthy"


def _summarize_signals(checks: list[MonitoringCheckResult]) -> str:
    if not checks:
        return "No latest monitor data"
    failed = sum(1 for c in checks if c.status == "failed")
    warning = sum(1 for c in checks if c.status == "warning")
    if failed and warning:
        return f"{failed} failed, {warning} warning"
    if failed:
        return f"{failed} failed"
    if warning:
        return f"{warning} warning"
    return f"{len(checks)} healthy"


def _group_flagged_components(
    flagged_ids: set[int],
    undirected_adj: dict[int, set[int]],
) -> list[set[int]]:
    visited: set[int] = set()
    components: list[set[int]] = []

    for start_id in sorted(flagged_ids):
        if start_id in visited:
            continue
        comp: set[int] = set()
        queue: deque[int] = deque([start_id])
        while queue:
            curr = queue.popleft()
            if curr in visited:
                continue
            visited.add(curr)
            comp.add(curr)
            for neighbor in sorted(undirected_adj.get(curr, set())):
                if neighbor in flagged_ids and neighbor not in visited:
                    queue.append(neighbor)
        components.append(comp)
    return components


def _enumerate_downstream_paths(
    origin_id: int,
    downstream_edges_map: dict[int, list[tuple[int, str]]],
    assets_by_id: dict[int, DataAsset],
    flagged_ids: set[int],
) -> tuple[dict[int, int], list[RcaDependencyPath]]:
    """Return shortest hop distances and all acyclic downstream paths from origin."""
    hop_distances: dict[int, int] = {origin_id: 0}
    queue: deque[int] = deque([origin_id])
    while queue:
        curr = queue.popleft()
        curr_hop = hop_distances[curr]
        for nxt_id, _rel in downstream_edges_map.get(curr, []):
            if nxt_id not in hop_distances:
                hop_distances[nxt_id] = curr_hop + 1
                queue.append(nxt_id)

    paths: list[RcaDependencyPath] = []
    origin_slug = assets_by_id[origin_id].slug

    def dfs(curr_id: int, node_path: list[int], rel_path: list[str]) -> None:
        for nxt_id, rel_type in sorted(
            downstream_edges_map.get(curr_id, []),
            key=lambda item: assets_by_id[item[0]].name,
        ):
            if nxt_id in node_path:
                continue
            next_nodes = [*node_path, nxt_id]
            next_rels = [*rel_path, rel_type]
            target_slug = assets_by_id[nxt_id].slug
            classification = (
                "observed_issue" if nxt_id in flagged_ids else "potentially_affected"
            )
            chain_text = " → ".join(
                f"{assets_by_id[next_nodes[idx]].name} ({next_rels[idx]})"
                for idx in range(len(next_rels))
            ) + f" → {assets_by_id[nxt_id].name}"
            paths.append(
                RcaDependencyPath(
                    from_slug=origin_slug,
                    to_slug=target_slug,
                    hop_count=len(next_rels),
                    impact_classification=classification,
                    node_slugs=[assets_by_id[n].slug for n in next_nodes],
                    relationship_types=next_rels,
                    summary=chain_text,
                )
            )
            dfs(nxt_id, next_nodes, next_rels)

    dfs(origin_id, [origin_id], [])
    paths.sort(key=lambda p: (p.hop_count, p.to_slug))
    return hop_distances, paths


def _confidence_label(
    score: float,
    margin_over_second: float | None,
    evidence_complete: bool,
) -> str:
    if not evidence_complete:
        return "Low Plausibility (Incomplete Evidence)"
    if score >= 75.0 and (margin_over_second is None or margin_over_second >= 20.0):
        return "High Plausibility"
    if score >= 50.0:
        return "Medium Plausibility"
    return "Low Plausibility"


def build_rca_investigations(
    assets: list[DataAsset],
    raw_edges: list[AssetLineage],
    results: list[MonitoringCheckResult],
) -> list[RcaIncidentDetailResponse]:
    """Derive deterministic RCA investigations from current DB records."""
    assets_by_id = {asset.id: asset for asset in assets}

    # Filter edges to valid assets
    valid_edges = [
        edge
        for edge in raw_edges
        if edge.upstream_asset_id in assets_by_id and edge.downstream_asset_id in assets_by_id
    ]

    upstream_map: dict[int, list[tuple[int, str]]] = defaultdict(list)
    downstream_map: dict[int, list[tuple[int, str]]] = defaultdict(list)
    undirected_adj: dict[int, set[int]] = defaultdict(set)

    for edge in valid_edges:
        upstream_map[edge.downstream_asset_id].append(
            (edge.upstream_asset_id, edge.relationship_type)
        )
        downstream_map[edge.upstream_asset_id].append(
            (edge.downstream_asset_id, edge.relationship_type)
        )
        undirected_adj[edge.upstream_asset_id].add(edge.downstream_asset_id)
        undirected_adj[edge.downstream_asset_id].add(edge.upstream_asset_id)

    # Sort results chronologically descending to find latest per config_id
    sorted_desc = sorted(
        results, key=lambda r: (r.detected_at, r.id), reverse=True
    )
    latest_by_config: dict[int, MonitoringCheckResult] = {}
    latest_by_asset: dict[int, list[MonitoringCheckResult]] = defaultdict(list)
    history_by_asset: dict[int, list[MonitoringCheckResult]] = defaultdict(list)

    for row in sorted_desc:
        if row.asset_id not in assets_by_id:
            continue
        history_by_asset[row.asset_id].append(row)
        if row.config_id not in latest_by_config:
            latest_by_config[row.config_id] = row
            latest_by_asset[row.asset_id].append(row)

    # Sort each asset's history oldest -> newest for onset calculation
    for asset_id in history_by_asset:
        history_by_asset[asset_id].sort(key=lambda r: (r.detected_at, r.id))

    flagged_ids = {
        asset_id
        for asset_id, checks in latest_by_asset.items()
        if any(check.status in {"failed", "warning"} for check in checks)
    }

    if not flagged_ids:
        return []

    components = _group_flagged_components(flagged_ids, undirected_adj)
    investigations: list[RcaIncidentDetailResponse] = []

    for comp_ids in components:
        # Compute earliest non-healthy onset timestamp per asset in this component
        onset_by_asset: dict[int, datetime | None] = {}
        has_history_by_asset: dict[int, bool] = {}

        for asset_id in comp_ids:
            hist = history_by_asset.get(asset_id, [])
            distinct_runs = {row.run_key for row in hist}
            has_multi_interval_history = len(distinct_runs) >= 2
            has_history_by_asset[asset_id] = has_multi_interval_history

            abnormal_hist = [row for row in hist if row.status in {"failed", "warning"}]
            onset_by_asset[asset_id] = abnormal_hist[0].detected_at if abnormal_hist else None

        valid_onsets = [
            ts for asset_id, ts in onset_by_asset.items()
            if has_history_by_asset[asset_id] and ts is not None
        ]
        earliest_onset: datetime | None = min(valid_onsets) if valid_onsets else None

        raw_candidates: list[dict] = []
        for asset_id in comp_ids:
            asset = assets_by_id[asset_id]
            latest_checks = latest_by_asset.get(asset_id, [])
            failed_checks = [c for c in latest_checks if c.status == "failed"]
            warning_checks = [c for c in latest_checks if c.status == "warning"]

            # Factor 1: Signal Severity (max 35)
            severity_score = min(
                MAX_SEVERITY_SCORE,
                len(failed_checks) * 17.5 + len(warning_checks) * 8.0,
            )
            severity_note = (
                f"{len(failed_checks)} failed and {len(warning_checks)} warning latest "
                f"signal(s) on {asset.name}."
            )

            # Factor 2: Upstream Topology Position (max 25)
            failing_upstreams = sorted(
                {
                    assets_by_id[up_id].slug
                    for up_id, _rel in upstream_map.get(asset_id, [])
                    if up_id in comp_ids
                }
            )
            if len(failing_upstreams) == 0:
                upstream_score = MAX_UPSTREAM_SCORE
                upstream_note = (
                    "No upstream asset currently shows a warning or failed signal — "
                    "consistent with a plausible upstream origin."
                )
            else:
                upstream_score = 5.0
                upstream_note = (
                    f"Upstream predecessor(s) {', '.join(failing_upstreams)} already show active "
                    "anomalies, lowering standalone origin likelihood."
                )

            # Factor 3: Earliest Onset Timing (max 20)
            asset_has_history = has_history_by_asset[asset_id]
            asset_onset = onset_by_asset[asset_id]
            deviations = [
                abs(c.deviation_pct)
                for c in [*failed_checks, *warning_checks]
                if c.deviation_pct is not None
            ]
            has_deviation_data = len(deviations) > 0
            evidence_complete = asset_has_history and has_deviation_data

            if not asset_has_history or asset_onset is None or earliest_onset is None:
                timing_score = 0.0
                timing_note = (
                    "Insufficient multi-interval monitoring history to establish onset ordering; "
                    "confidence reduced."
                )
            else:
                lag_minutes = max(0.0, (asset_onset - earliest_onset).total_seconds() / 60.0)
                if lag_minutes == 0.0:
                    timing_score = MAX_TIMING_SCORE
                    timing_note = (
                        f"Earliest anomaly onset in this investigation "
                        f"({asset_onset.strftime('%Y-%m-%d %H:%M UTC')})."
                    )
                else:
                    timing_score = max(
                        4.0,
                        round(MAX_TIMING_SCORE - min(lag_minutes, 60.0) * (16.0 / 60.0), 1),
                    )
                    timing_note = (
                        f"First degraded {lag_minutes:g} min after the earliest signal "
                        f"({asset_onset.strftime('%Y-%m-%d %H:%M UTC')})."
                    )

            # Factor 4: Downstream Correlation & Deviation Magnitude (max 20)
            correlated_downstreams = sorted(
                {
                    assets_by_id[down_id].slug
                    for down_id, _rel in downstream_map.get(asset_id, [])
                    if down_id in comp_ids
                }
            )
            downstream_pts = 10.0 if correlated_downstreams else 0.0
            max_abs_dev = max(deviations) if deviations else 0.0
            deviation_pts = min(10.0, round((max_abs_dev / 100.0) * 10.0, 1)) if deviations else 0.0
            corr_score = min(MAX_CORRELATION_SCORE, round(downstream_pts + deviation_pts, 1))
            if correlated_downstreams:
                corr_note = (
                    f"Correlated with active downstream anomaly on "
                    f"{', '.join(correlated_downstreams)} (+{downstream_pts:g}) "
                    f"and peak deviation of {max_abs_dev:.1f}% (+{deviation_pts:g})."
                )
            elif has_deviation_data:
                corr_note = (
                    f"No active downstream anomalies correlated (+0); "
                    f"peak deviation of {max_abs_dev:.1f}% (+{deviation_pts:g})."
                )
            else:
                corr_note = (
                    "No active downstream anomalies and missing deviation metrics; "
                    "confidence reduced."
                )

            total_score = round(
                min(
                    TOTAL_MAX_SCORE,
                    severity_score + upstream_score + timing_score + corr_score,
                ),
                1,
            )

            breakdown = [
                RcaFactorScore(
                    key="severity",
                    label="Signal Severity",
                    score=round(severity_score, 1),
                    max_score=MAX_SEVERITY_SCORE,
                    explanation=severity_note,
                ),
                RcaFactorScore(
                    key="upstream_position",
                    label="Upstream Position",
                    score=round(upstream_score, 1),
                    max_score=MAX_UPSTREAM_SCORE,
                    explanation=upstream_note,
                ),
                RcaFactorScore(
                    key="onset_timing",
                    label="Earliest Onset Timing",
                    score=round(timing_score, 1),
                    max_score=MAX_TIMING_SCORE,
                    explanation=timing_note,
                ),
                RcaFactorScore(
                    key="correlation_and_deviation",
                    label="Downstream Correlation & Deviation",
                    score=round(corr_score, 1),
                    max_score=MAX_CORRELATION_SCORE,
                    explanation=corr_note,
                ),
            ]

            missing_notes = []
            if not asset_has_history:
                missing_notes.append("multi-interval history is missing")
            if not has_deviation_data:
                missing_notes.append("deviation percentages are unavailable")
            uncertainty_note = (
                "Incomplete evidence ("
                + " and ".join(missing_notes)
                + "); plausibility confidence is capped at Low. "
                if missing_notes
                else ""
            ) + (
                "Ranking reflects monitoring evidence and lineage topology only; "
                "it does not prove causal responsibility."
            )

            rationale = (
                f"{asset.name} scored {total_score:g}/100 based on {len(failed_checks)} failed "
                f"and {len(warning_checks)} warning check(s), "
                f"{len(failing_upstreams)} anomalous upstream dependency(ies), and "
                f"{len(correlated_downstreams)} correlated downstream anomaly(ies)."
            )

            raw_candidates.append(
                {
                    "asset": asset,
                    "score": total_score,
                    "evidence_complete": evidence_complete,
                    "first_detected_at": asset_onset,
                    "failed_count": len(failed_checks),
                    "warning_count": len(warning_checks),
                    "failing_upstreams": failing_upstreams,
                    "correlated_downstreams": correlated_downstreams,
                    "breakdown": breakdown,
                    "rationale": rationale,
                    "uncertainty_note": uncertainty_note,
                }
            )

        raw_candidates.sort(
            key=lambda c: (-c["score"], -c["failed_count"], c["asset"].name)
        )
        second_score = raw_candidates[1]["score"] if len(raw_candidates) > 1 else None

        candidates: list[RcaCandidateRead] = []
        for idx, item in enumerate(raw_candidates, start=1):
            margin = (item["score"] - second_score) if idx == 1 and second_score is not None else None
            confidence = _confidence_label(item["score"], margin, item["evidence_complete"])
            asset = item["asset"]
            candidates.append(
                RcaCandidateRead(
                    rank=idx,
                    asset_id=asset.id,
                    asset_slug=asset.slug,
                    asset_name=asset.name,
                    schema_name=asset.schema_name,
                    domain=asset.domain,
                    asset_type=asset.asset_type,
                    owner=asset.owner,
                    source_system=asset.source_system,
                    plausibility_score=item["score"],
                    max_score=TOTAL_MAX_SCORE,
                    confidence_label=confidence,
                    evidence_complete=item["evidence_complete"],
                    first_detected_at=item["first_detected_at"],
                    failed_signal_count=item["failed_count"],
                    warning_signal_count=item["warning_count"],
                    failing_upstream_slugs=item["failing_upstreams"],
                    correlated_downstream_slugs=item["correlated_downstreams"],
                    score_breakdown=item["breakdown"],
                    rationale=item["rationale"],
                    uncertainty_note=item["uncertainty_note"],
                )
            )

        top = candidates[0]
        origin_id = top.asset_id

        # Supporting evidence: checked healthy upstream assets connected to this incident
        checked_healthy_upstreams: list[RcaHealthyUpstreamCheck] = []
        seen_healthy_up_ids: set[int] = set()
        for member_id in sorted(comp_ids, key=lambda aid: assets_by_id[aid].name):
            member_asset = assets_by_id[member_id]
            for up_id, rel_type in sorted(
                upstream_map.get(member_id, []), key=lambda item: assets_by_id[item[0]].name
            ):
                if up_id in comp_ids or up_id in seen_healthy_up_ids:
                    continue
                up_checks = latest_by_asset.get(up_id, [])
                if not up_checks or any(c.status != "healthy" for c in up_checks):
                    continue
                up_asset = assets_by_id[up_id]
                seen_healthy_up_ids.add(up_id)
                checked_healthy_upstreams.append(
                    RcaHealthyUpstreamCheck(
                        asset_id=up_asset.id,
                        asset_slug=up_asset.slug,
                        asset_name=up_asset.name,
                        relationship_type=rel_type,
                        connected_to_slug=member_asset.slug,
                        monitor_count=len(up_checks),
                        all_healthy=True,
                        latest_observations=[
                            _to_observation(c, up_asset)
                            for c in sorted(up_checks, key=lambda r: r.signal_type)
                        ],
                    )
                )

        # Evidence timeline: all abnormal (warning/failed) checks for assets in this component
        evidence_rows = [
            row
            for asset_id in comp_ids
            for row in history_by_asset.get(asset_id, [])
            if row.status in {"failed", "warning"}
        ]
        evidence_rows.sort(key=lambda r: (r.detected_at, assets_by_id[r.asset_id].name, r.signal_type))
        evidence = [_to_observation(row, assets_by_id[row.asset_id]) for row in evidence_rows]

        # Downstream impact from top plausible origin
        hop_distances, dependency_paths = _enumerate_downstream_paths(
            origin_id, downstream_map, assets_by_id, comp_ids
        )
        downstream_reachable = set(hop_distances.keys()) - {origin_id}
        observed_issue_slugs = sorted(
            assets_by_id[aid].slug for aid in downstream_reachable if aid in comp_ids
        )
        potentially_affected_slugs = sorted(
            assets_by_id[aid].slug for aid in downstream_reachable if aid not in comp_ids
        )

        # Build subgraph nodes/edges (origin + downstream impact + checked healthy upstreams)
        subgraph_ids = set(hop_distances.keys()) | comp_ids | seen_healthy_up_ids
        impact_nodes: list[RcaImpactNode] = []
        for aid in sorted(subgraph_ids):
            asset = assets_by_id[aid]
            checks = latest_by_asset.get(aid, [])
            up_slugs = sorted(
                assets_by_id[uid].slug for uid, _ in upstream_map.get(aid, []) if uid in subgraph_ids
            )
            down_slugs = sorted(
                assets_by_id[did].slug for did, _ in downstream_map.get(aid, []) if did in subgraph_ids
            )
            if aid == origin_id:
                role = "origin_candidate"
            elif aid in comp_ids:
                role = "observed_issue"
            elif aid in potentially_affected_slugs_ids(downstream_reachable, comp_ids):
                role = "potentially_affected"
            else:
                role = "checked_healthy_upstream"

            impact_nodes.append(
                RcaImpactNode(
                    id=asset.id,
                    slug=asset.slug,
                    name=asset.name,
                    schema_name=asset.schema_name,
                    asset_type=asset.asset_type,
                    domain=asset.domain,
                    owner=asset.owner,
                    source_system=asset.source_system,
                    update_frequency=asset.update_frequency,
                    is_synthetic=asset.is_synthetic,
                    stage=_derive_stage(len(up_slugs), len(down_slugs)),
                    upstream_count=len(up_slugs),
                    downstream_count=len(down_slugs),
                    upstream_slugs=up_slugs,
                    downstream_slugs=down_slugs,
                    impact_role=role,
                    hop_distance=hop_distances.get(aid),
                    monitor_status=_worst_status(checks),
                    active_signal_summary=_summarize_signals(checks),
                )
            )

        impact_edges: list[RcaImpactEdge] = []
        for edge in valid_edges:
            if edge.upstream_asset_id in subgraph_ids and edge.downstream_asset_id in subgraph_ids:
                on_path = (
                    edge.upstream_asset_id in hop_distances
                    and edge.downstream_asset_id in hop_distances
                )
                impact_edges.append(
                    RcaImpactEdge(
                        id=edge.id,
                        source_id=edge.upstream_asset_id,
                        source_slug=assets_by_id[edge.upstream_asset_id].slug,
                        target_id=edge.downstream_asset_id,
                        target_slug=assets_by_id[edge.downstream_asset_id].slug,
                        relationship_type=edge.relationship_type,
                        description=edge.description,
                        is_on_impact_path=on_path,
                    )
                )

        # Incident summary metadata
        all_timestamps = [row.detected_at for row in evidence_rows]
        detected_at = min(all_timestamps)
        latest_signal_at = max(
            row.detected_at
            for aid in comp_ids
            for row in latest_by_asset.get(aid, [])
        )
        has_failed = any(c.failed_signal_count > 0 for c in candidates)
        latest_signal_count = sum(
            c.failed_signal_count + c.warning_signal_count for c in candidates
        )

        summary = RcaIncidentSummary(
            incident_id=f"inc-{top.asset_slug}",
            title=f"{top.asset_name} freshness & volume investigation"
            if top.failed_signal_count >= 2
            else f"{top.asset_name} monitoring anomaly investigation",
            status="open",
            severity="critical" if has_failed else "warning",
            detected_at=detected_at,
            latest_signal_at=latest_signal_at,
            affected_asset_count=len(comp_ids),
            observed_signal_count=latest_signal_count,
            potentially_affected_count=len(potentially_affected_slugs),
            top_candidate_slug=top.asset_slug,
            top_candidate_name=top.asset_name,
            top_candidate_score=top.plausibility_score,
            confidence_label=top.confidence_label,
            evidence_complete=all(c.evidence_complete for c in candidates),
            is_synthetic_dataset=any(assets_by_id[aid].is_synthetic for aid in comp_ids),
        )

        investigations.append(
            RcaIncidentDetailResponse(
                incident=summary,
                disclaimer=NON_CAUSATION_DISCLAIMER,
                methodology_note=METHODOLOGY_NOTE,
                candidates=candidates,
                checked_healthy_upstreams=checked_healthy_upstreams,
                evidence=evidence,
                impact=RcaImpactSummary(
                    origin_candidate_slug=top.asset_slug,
                    observed_issue_slugs=observed_issue_slugs,
                    potentially_affected_slugs=potentially_affected_slugs,
                    checked_healthy_upstream_slugs=[
                        u.asset_slug for u in checked_healthy_upstreams
                    ],
                    dependency_paths=dependency_paths,
                    impact_nodes=impact_nodes,
                    impact_edges=impact_edges,
                ),
                is_synthetic_dataset=summary.is_synthetic_dataset,
            )
        )

    investigations.sort(
        key=lambda inv: (
            0 if inv.incident.severity == "critical" else 1,
            -inv.incident.top_candidate_score,
            inv.incident.detected_at,
        )
    )
    return investigations


def potentially_affected_slugs_ids(
    downstream_reachable: set[int], comp_ids: set[int]
) -> set[int]:
    return downstream_reachable - comp_ids
