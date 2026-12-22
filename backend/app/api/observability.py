from collections import defaultdict
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.asset import AssetLineage, DataAsset
from app.models.observability import MonitorConfig, MonitoringCheckResult
from app.schemas.observability import (
    AssetObservabilityDetailResponse,
    CorrelatedUpstreamIssue,
    MonitorConfigRead,
    MonitoringCheckRead,
    ObservabilityFacetAsset,
    ObservabilityHistoryResponse,
    ObservabilityListResponse,
    ObservabilitySummary,
)

router = APIRouter(prefix="/observability", tags=["Observability"])

STATUS_ORDER = {"failed": 0, "warning": 1, "healthy": 2}


def _load_context(db: Session):
    assets = db.scalars(select(DataAsset).order_by(DataAsset.name)).all()
    configs = db.scalars(select(MonitorConfig).order_by(MonitorConfig.id)).all()
    results = db.scalars(
        select(MonitoringCheckResult).order_by(
            MonitoringCheckResult.detected_at.desc(), MonitoringCheckResult.id.desc()
        )
    ).all()
    edges = db.scalars(select(AssetLineage).order_by(AssetLineage.id)).all()

    assets_by_id = {asset.id: asset for asset in assets}
    configs_by_id = {cfg.id: cfg for cfg in configs}

    # Latest result per monitor config_id (first hit since results are ordered desc)
    latest_by_config: dict[int, MonitoringCheckResult] = {}
    latest_by_asset: dict[int, list[MonitoringCheckResult]] = defaultdict(list)
    for row in results:
        if row.config_id not in latest_by_config:
            latest_by_config[row.config_id] = row
            latest_by_asset[row.asset_id].append(row)

    # Map downstream asset_id -> list of (upstream_asset, relationship_type)
    upstream_edges_by_downstream: dict[int, list[tuple[DataAsset, str]]] = defaultdict(list)
    for edge in edges:
        upstream_asset = assets_by_id.get(edge.upstream_asset_id)
        if upstream_asset is not None:
            upstream_edges_by_downstream[edge.downstream_asset_id].append(
                (upstream_asset, edge.relationship_type)
            )

    return assets, assets_by_id, configs, configs_by_id, results, latest_by_config, latest_by_asset, upstream_edges_by_downstream


def _build_correlated_issues(
    asset_id: int,
    check_status: str,
    latest_by_asset: dict[int, list[MonitoringCheckResult]],
    upstream_edges_by_downstream: dict[int, list[tuple[DataAsset, str]]],
) -> list[CorrelatedUpstreamIssue]:
    if check_status not in {"warning", "failed"}:
        return []
    correlated: list[CorrelatedUpstreamIssue] = []
    for upstream_asset, rel_type in sorted(
        upstream_edges_by_downstream.get(asset_id, []), key=lambda item: item[0].name
    ):
        for up_check in latest_by_asset.get(upstream_asset.id, []):
            if up_check.status in {"warning", "failed"}:
                correlated.append(
                    CorrelatedUpstreamIssue(
                        asset_id=upstream_asset.id,
                        asset_slug=upstream_asset.slug,
                        asset_name=upstream_asset.name,
                        relationship_type=rel_type,
                        signal_type=up_check.signal_type,
                        status=up_check.status,
                        note=(
                            f"Upstream asset '{upstream_asset.name}' ({rel_type}) has a "
                            f"{up_check.status} {up_check.signal_type} check. "
                            "Correlated via lineage only — does not prove causation."
                        ),
                    )
                )
    return correlated


def _serialize_check(
    row: MonitoringCheckResult,
    asset: DataAsset,
    cfg: MonitorConfig,
    correlated: list[CorrelatedUpstreamIssue] | None = None,
) -> MonitoringCheckRead:
    return MonitoringCheckRead(
        id=row.id,
        config_id=row.config_id,
        asset_id=row.asset_id,
        asset_slug=asset.slug,
        asset_name=asset.name,
        schema_name=asset.schema_name,
        domain=asset.domain,
        asset_type=asset.asset_type,
        update_frequency=asset.update_frequency,
        run_key=row.run_key,
        signal_type=row.signal_type,
        status=row.status,
        expected_value=row.expected_value,
        observed_value=row.observed_value,
        expected_unit=row.expected_unit,
        warning_threshold=cfg.warning_threshold,
        failure_threshold=cfg.failure_threshold,
        deviation_pct=row.deviation_pct,
        explanation=row.explanation,
        scenario_tag=row.scenario_tag,
        is_injected_issue=row.is_injected_issue,
        is_synthetic=row.is_synthetic,
        detected_at=row.detected_at,
        correlated_upstream_issues=correlated or [],
    )


def _matches_asset_filter(asset: DataAsset, asset_filter: str | None) -> bool:
    if not asset_filter:
        return True
    if asset_filter.isdigit():
        return asset.id == int(asset_filter)
    return asset.slug == asset_filter


@router.get("", response_model=ObservabilityListResponse)
def list_latest_monitoring_checks(
    asset: str | None = Query(default=None, max_length=120),
    signal_type: str | None = Query(default=None, max_length=40),
    status: str | None = Query(default=None, max_length=24),
    db: Session = Depends(get_db),
) -> ObservabilityListResponse:
    try:
        (
            assets,
            assets_by_id,
            _configs,
            configs_by_id,
            _results,
            latest_by_config,
            latest_by_asset,
            upstream_edges_by_downstream,
        ) = _load_context(db)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable while querying monitoring checks.",
        ) from exc

    all_latest: list[MonitoringCheckRead] = []
    for cfg_id, row in latest_by_config.items():
        asset_obj = assets_by_id.get(row.asset_id)
        cfg_obj = configs_by_id.get(cfg_id)
        if not asset_obj or not cfg_obj:
            continue
        correlated = _build_correlated_issues(
            asset_obj.id, row.status, latest_by_asset, upstream_edges_by_downstream
        )
        all_latest.append(_serialize_check(row, asset_obj, cfg_obj, correlated))

    # Summary reflects the full set of latest monitors so KPI cards stay accurate
    summary = ObservabilitySummary(
        total_monitors=len(all_latest),
        healthy_count=sum(1 for item in all_latest if item.status == "healthy"),
        warning_count=sum(1 for item in all_latest if item.status == "warning"),
        failed_count=sum(1 for item in all_latest if item.status == "failed"),
        injected_issue_count=sum(1 for item in all_latest if item.is_injected_issue),
    )

    filtered = [
        item
        for item in all_latest
        if _matches_asset_filter(assets_by_id[item.asset_id], asset)
        and (not signal_type or item.signal_type == signal_type)
        and (not status or item.status == status)
    ]
    filtered.sort(
        key=lambda item: (
            STATUS_ORDER.get(item.status, 9),
            item.asset_name,
            item.signal_type,
        )
    )

    return ObservabilityListResponse(
        items=filtered,
        summary=summary,
        assets=[ObservabilityFacetAsset(slug=a.slug, name=a.name) for a in assets],
        signal_types=sorted({item.signal_type for item in all_latest}),
        statuses=["failed", "warning", "healthy"],
        is_synthetic_dataset=any(item.is_synthetic for item in all_latest) if all_latest else True,
    )


@router.get("/history", response_model=ObservabilityHistoryResponse)
def get_monitoring_history(
    asset: str | None = Query(default=None, max_length=120),
    signal_type: str | None = Query(default=None, max_length=40),
    status: str | None = Query(default=None, max_length=24),
    order: Literal["asc", "desc"] = Query(default="asc"),
    limit: int = Query(default=60, ge=1, le=200),
    db: Session = Depends(get_db),
) -> ObservabilityHistoryResponse:
    try:
        (
            _assets,
            assets_by_id,
            _configs,
            configs_by_id,
            results,
            _latest_by_config,
            latest_by_asset,
            upstream_edges_by_downstream,
        ) = _load_context(db)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable while querying monitoring history.",
        ) from exc

    ordered_rows = list(reversed(results)) if order == "asc" else results
    items: list[MonitoringCheckRead] = []
    for row in ordered_rows:
        asset_obj = assets_by_id.get(row.asset_id)
        cfg_obj = configs_by_id.get(row.config_id)
        if not asset_obj or not cfg_obj:
            continue
        if not _matches_asset_filter(asset_obj, asset):
            continue
        if signal_type and row.signal_type != signal_type:
            continue
        if status and row.status != status:
            continue

        correlated = (
            _build_correlated_issues(
                asset_obj.id, row.status, latest_by_asset, upstream_edges_by_downstream
            )
            if row.run_key == "seed-obs-latest"
            else []
        )
        items.append(_serialize_check(row, asset_obj, cfg_obj, correlated))

    limited = items[:limit]
    return ObservabilityHistoryResponse(
        items=limited,
        total=len(items),
        order=order,
        is_synthetic_dataset=any(item.is_synthetic for item in limited) if limited else True,
    )


@router.get("/{asset_identifier}", response_model=AssetObservabilityDetailResponse)
def get_asset_observability(
    asset_identifier: str,
    db: Session = Depends(get_db),
) -> AssetObservabilityDetailResponse:
    try:
        (
            assets,
            assets_by_id,
            configs,
            configs_by_id,
            results,
            latest_by_config,
            latest_by_asset,
            upstream_edges_by_downstream,
        ) = _load_context(db)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable while retrieving asset observability details.",
        ) from exc

    target = next((a for a in assets if _matches_asset_filter(a, asset_identifier)), None)
    if target is None:
        raise HTTPException(
            status_code=404,
            detail=f"Data asset '{asset_identifier}' was not found.",
        )

    target_configs = [cfg for cfg in configs if cfg.asset_id == target.id]
    latest_checks = [
        _serialize_check(
            latest_by_config[cfg.id],
            target,
            cfg,
            _build_correlated_issues(
                target.id,
                latest_by_config[cfg.id].status,
                latest_by_asset,
                upstream_edges_by_downstream,
            ),
        )
        for cfg in target_configs
        if cfg.id in latest_by_config
    ]
    history = [
        _serialize_check(row, target, configs_by_id[row.config_id])
        for row in reversed(results)
        if row.asset_id == target.id and row.config_id in configs_by_id
    ]

    return AssetObservabilityDetailResponse(
        asset_id=target.id,
        asset_slug=target.slug,
        asset_name=target.name,
        schema_name=target.schema_name,
        update_frequency=target.update_frequency,
        configs=[
            MonitorConfigRead(
                id=cfg.id,
                asset_id=cfg.asset_id,
                asset_slug=target.slug,
                signal_type=cfg.signal_type,
                expected_value=cfg.expected_value,
                expected_unit=cfg.expected_unit,
                warning_threshold=cfg.warning_threshold,
                failure_threshold=cfg.failure_threshold,
                description=cfg.description,
                is_synthetic=cfg.is_synthetic,
            )
            for cfg in target_configs
        ],
        latest_checks=latest_checks,
        history=history,
        is_synthetic_dataset=any(item.is_synthetic for item in latest_checks)
        if latest_checks
        else True,
    )
