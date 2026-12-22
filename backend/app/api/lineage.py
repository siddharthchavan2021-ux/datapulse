from collections import deque

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.db.session import get_db
from app.models.asset import AssetLineage, DataAsset
from app.models.observability import MonitoringCheckResult
from app.models.operations import IncidentOccurrence, ReconciliationRecord
from app.schemas.lineage import (
    AssetLineageDetailResponse,
    LineageEdgeRead,
    LineageGraphResponse,
    LineageNodeRead,
)
from app.services.trust_engine import DEFAULT_TRUST_CONFIG, evaluate_trust_assessments

router = APIRouter(prefix="/lineage", tags=["Data Lineage"])


def _derive_stage(upstream_count: int, downstream_count: int) -> str:
    if upstream_count == 0 and downstream_count > 0:
        return "source"
    if upstream_count > 0 and downstream_count == 0:
        return "consumer"
    if upstream_count == 0 and downstream_count == 0:
        return "standalone"
    return "transformation"


def _build_graph_structures(
    assets: list[DataAsset],
    raw_edges: list[AssetLineage],
) -> tuple[dict[int, LineageNodeRead], list[LineageEdgeRead]]:
    by_id = {asset.id: asset for asset in assets}
    upstream_map: dict[int, list[str]] = {asset.id: [] for asset in assets}
    downstream_map: dict[int, list[str]] = {asset.id: [] for asset in assets}
    edges: list[LineageEdgeRead] = []

    for edge in raw_edges:
        upstream_asset = by_id.get(edge.upstream_asset_id)
        downstream_asset = by_id.get(edge.downstream_asset_id)
        if not upstream_asset or not downstream_asset:
            continue
        upstream_map[downstream_asset.id].append(upstream_asset.slug)
        downstream_map[upstream_asset.id].append(downstream_asset.slug)
        edges.append(
            LineageEdgeRead(
                id=edge.id,
                source_id=upstream_asset.id,
                source_slug=upstream_asset.slug,
                target_id=downstream_asset.id,
                target_slug=downstream_asset.slug,
                relationship_type=edge.relationship_type,
                description=edge.description,
            )
        )

    nodes_by_id: dict[int, LineageNodeRead] = {}
    for asset in assets:
        up_slugs = sorted(upstream_map[asset.id])
        down_slugs = sorted(downstream_map[asset.id])
        nodes_by_id[asset.id] = LineageNodeRead(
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
        )

    return nodes_by_id, edges


def _collect_reachable(
    start_id: int,
    adjacency: dict[int, list[int]],
) -> set[int]:
    visited: set[int] = set()
    queue: deque[int] = deque(adjacency.get(start_id, []))
    while queue:
        current = queue.popleft()
        if current == start_id or current in visited:
            continue
        visited.add(current)
        for nxt in adjacency.get(current, []):
            if nxt != start_id and nxt not in visited:
                queue.append(nxt)
    return visited


@router.get("", response_model=LineageGraphResponse)
def get_lineage_graph(db: Session = Depends(get_db)) -> LineageGraphResponse:
    try:
        assets = db.scalars(select(DataAsset).order_by(DataAsset.id)).all()
        raw_edges = db.scalars(select(AssetLineage).order_by(AssetLineage.id)).all()
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable while loading data lineage graph.",
        ) from exc

    nodes_by_id, edges = _build_graph_structures(assets, raw_edges)
    nodes = list(nodes_by_id.values())
    asset_types = sorted({node.asset_type for node in nodes})
    return LineageGraphResponse(
        nodes=nodes,
        edges=edges,
        total_nodes=len(nodes),
        total_edges=len(edges),
        asset_types=asset_types,
        is_synthetic_dataset=any(node.is_synthetic for node in nodes) if nodes else True,
    )


@router.get("/{asset_identifier}", response_model=AssetLineageDetailResponse)
def get_asset_lineage(
    asset_identifier: str,
    db: Session = Depends(get_db),
) -> AssetLineageDetailResponse:
    try:
        assets = db.scalars(select(DataAsset).order_by(DataAsset.id)).all()
        raw_edges = db.scalars(select(AssetLineage).order_by(AssetLineage.id)).all()
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable while loading asset lineage dependencies.",
        ) from exc

    target = None
    if asset_identifier.isdigit():
        target_id = int(asset_identifier)
        target = next((asset for asset in assets if asset.id == target_id), None)
    else:
        target = next((asset for asset in assets if asset.slug == asset_identifier), None)

    if target is None:
        raise HTTPException(
            status_code=404,
            detail=f"Data asset '{asset_identifier}' was not found.",
        )

    nodes_by_id, edges = _build_graph_structures(assets, raw_edges)

    upstream_adj: dict[int, list[int]] = {}
    downstream_adj: dict[int, list[int]] = {}
    for edge in edges:
        upstream_adj.setdefault(edge.target_id, []).append(edge.source_id)
        downstream_adj.setdefault(edge.source_id, []).append(edge.target_id)

    upstream_ids = _collect_reachable(target.id, upstream_adj)
    downstream_ids = _collect_reachable(target.id, downstream_adj)

    upstream_nodes = sorted(
        (nodes_by_id[node_id] for node_id in upstream_ids),
        key=lambda node: node.name,
    )
    downstream_nodes = sorted(
        (nodes_by_id[node_id] for node_id in downstream_ids),
        key=lambda node: node.name,
    )

    relevant_ids = {target.id} | upstream_ids | downstream_ids
    relevant_edges = [
        edge
        for edge in edges
        if edge.source_id in relevant_ids and edge.target_id in relevant_ids
        and (
            (edge.source_id in upstream_ids and edge.target_id in (upstream_ids | {target.id}))
            or (edge.source_id in (downstream_ids | {target.id}) and edge.target_id in downstream_ids)
        )
    ]

    return AssetLineageDetailResponse(
        node=nodes_by_id[target.id],
        upstream_nodes=upstream_nodes,
        downstream_nodes=downstream_nodes,
        edges=relevant_edges,
        total_upstream=len(upstream_nodes),
        total_downstream=len(downstream_nodes),
        is_synthetic_dataset=any(
            n.is_synthetic for n in [nodes_by_id[target.id], *upstream_nodes, *downstream_nodes]
        ),
    )


@router.get("/impact/{incident_code}")
def get_incident_lineage_impact(
    incident_code: str,
    db: Session = Depends(get_db),
) -> dict:
    """Return incident-aware lineage impact classification (cycle-safe BFS)."""
    try:
        assets = db.scalars(
            select(DataAsset).options(selectinload(DataAsset.columns)).order_by(DataAsset.id)
        ).all()
        raw_edges = db.scalars(select(AssetLineage).order_by(AssetLineage.id)).all()
        results = db.scalars(
            select(MonitoringCheckResult).order_by(
                MonitoringCheckResult.detected_at.desc(), MonitoringCheckResult.id.desc()
            )
        ).all()
        recons = db.scalars(
            select(ReconciliationRecord).where(ReconciliationRecord.is_latest.is_(True))
        ).all()
        inc = db.scalars(
            select(IncidentOccurrence).where(IncidentOccurrence.incident_code == incident_code)
        ).first()
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable while computing incident lineage impact.",
        ) from exc

    if inc is None:
        raise HTTPException(
            status_code=404, detail=f"Incident '{incident_code}' was not found."
        )

    nodes_by_id, edges = _build_graph_structures(assets, raw_edges)
    _ts, trust_items = evaluate_trust_assessments(assets, raw_edges, results, DEFAULT_TRUST_CONFIG)
    trust_by_slug = {item.slug: item for item in trust_items}

    latest_by_config: dict[int, MonitoringCheckResult] = {}
    latest_by_asset: dict[int, list[MonitoringCheckResult]] = {}
    for row in results:
        if row.config_id not in latest_by_config:
            latest_by_config[row.config_id] = row
            latest_by_asset.setdefault(row.asset_id, []).append(row)

    recon_by_dest = {r.destination_asset_id: r for r in recons}
    downstream_adj: dict[int, list[int]] = {}
    for edge in edges:
        downstream_adj.setdefault(edge.source_id, []).append(edge.target_id)

    origin_id = inc.originating_asset_id
    reachable_downstream = _collect_reachable(origin_id, downstream_adj)

    node_impacts = []
    for asset_id, node in nodes_by_id.items():
        checks = latest_by_asset.get(asset_id, [])
        trust = trust_by_slug.get(node.slug)
        recon = recon_by_dest.get(asset_id)
        has_failed = any(c.status == "failed" for c in checks)
        has_warning = any(c.status == "warning" for c in checks)
        vol_check = next((c for c in checks if c.signal_type == "volume"), None)

        if asset_id == origin_id:
            impact_class = "origin_failure" if (has_failed or inc.is_active) else "healthy"
            impact_reason = (
                f"Originating candidate for {inc.incident_code} ({inc.status})."
            )
        elif asset_id in reachable_downstream:
            if has_failed:
                impact_class = "confirmed_impact"
                impact_reason = "Downstream asset has confirmed failed monitoring checks."
            elif has_warning:
                impact_class = "warning_degraded"
                impact_reason = "Downstream asset shows active warning (degraded freshness/volume)."
            elif not checks:
                impact_class = "unknown"
                impact_reason = "No monitoring checks configured; impact cannot be confirmed."
            else:
                impact_class = "potential_impact"
                impact_reason = (
                    "Connected downstream via lineage; local checks are currently healthy "
                    "(potential impact, not confirmed)."
                )
        elif has_failed:
            impact_class = "origin_failure"
            impact_reason = "Active failed check outside this incident's downstream chain."
        elif has_warning:
            impact_class = "warning_degraded"
            impact_reason = "Active warning check."
        elif not checks:
            impact_class = "unknown"
            impact_reason = "Missing monitoring evidence."
        else:
            impact_class = "healthy"
            impact_reason = "Healthy independent asset (no active impact observed)."

        node_impacts.append(
            {
                **node.model_dump(),
                "impact_class": impact_class,
                "impact_reason": impact_reason,
                "latest_record_count": vol_check.observed_value if vol_check else None,
                "last_updated_at": checks[0].detected_at.isoformat() if checks else None,
                "trust_score": trust.overall_score if trust else None,
                "trust_status": trust.trust_status if trust else None,
                "monitor_status": trust.direct_monitoring_status if trust else "unknown",
                "reconciliation_status": recon.status if recon else None,
                "quality_checks": [
                    {
                        "signal_type": c.signal_type,
                        "status": c.status,
                        "observed_value": c.observed_value,
                        "expected_value": c.expected_value,
                        "expected_unit": c.expected_unit,
                    }
                    for c in sorted(checks, key=lambda r: r.signal_type)
                ],
                "related_incident_codes": [inc.incident_code]
                if asset_id == origin_id or asset_id in reachable_downstream
                else [],
            }
        )

    impacted_edge_ids = [
        edge.id
        for edge in edges
        if (edge.source_id == origin_id or edge.source_id in reachable_downstream)
        and edge.target_id in reachable_downstream
    ]

    return {
        "incident_code": inc.incident_code,
        "incident_status": inc.status,
        "origin_slug": nodes_by_id[origin_id].slug if origin_id in nodes_by_id else "",
        "nodes": node_impacts,
        "edges": [edge.model_dump() for edge in edges],
        "impacted_edge_ids": impacted_edge_ids,
        "distinction_note": (
            "Lineage indicates possible impact only. Confirmed impact requires failed "
            "downstream checks or batch reconciliation evidence."
        ),
    }
