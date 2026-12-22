from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.db.session import get_db
from app.models.asset import AssetLineage, DataAsset
from app.models.governance import GovernanceFinding
from app.models.observability import MonitoringCheckResult
from app.models.operations import ReconciliationRecord
from app.schemas.trust import TrustDetailResponse, TrustListResponse
from app.services.purpose_trust_engine import (
    PURPOSE_POLICIES,
    evaluate_purpose_assessment,
    resolve_purpose_policy,
)
from app.services.trust_engine import DEFAULT_TRUST_CONFIG, evaluate_trust_assessments

router = APIRouter(prefix="/trust", tags=["Trust Center"])


def _load_trust_context(db: Session):
    assets = db.scalars(
        select(DataAsset).options(selectinload(DataAsset.columns)).order_by(DataAsset.name)
    ).all()
    edges = db.scalars(select(AssetLineage).order_by(AssetLineage.id)).all()
    results = db.scalars(
        select(MonitoringCheckResult).order_by(
            MonitoringCheckResult.detected_at.desc(), MonitoringCheckResult.id.desc()
        )
    ).all()
    return evaluate_trust_assessments(assets, edges, results, DEFAULT_TRUST_CONFIG)


@router.get("", response_model=TrustListResponse)
def list_trust_assessments(
    search: str | None = Query(default=None, max_length=120),
    status: str | None = Query(default=None, max_length=40),
    domain: str | None = Query(default=None, max_length=80),
    db: Session = Depends(get_db),
) -> TrustListResponse:
    try:
        summary, assessments = _load_trust_context(db)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable while computing trust assessments.",
        ) from exc

    domains = sorted({item.domain for item in assessments})
    filtered = assessments
    if domain:
        filtered = [item for item in filtered if item.domain == domain]
    if status:
        filtered = [item for item in filtered if item.trust_status == status]
    if search and search.strip():
        needle = search.strip().lower()
        filtered = [
            item
            for item in filtered
            if needle in item.name.lower()
            or needle in item.schema_name.lower()
            or needle in item.owner.lower()
            or needle in item.domain.lower()
        ]

    return TrustListResponse(
        summary=summary,
        scoring_rules=DEFAULT_TRUST_CONFIG.to_rules_read(),
        items=filtered,
        domains=domains,
        statuses=["Low Trust", "Needs Attention", "Trusted"],
        is_synthetic_dataset=any(item.is_synthetic for item in assessments)
        if assessments
        else True,
    )


@router.get("/purposes")
def list_trust_purposes() -> dict:
    return {
        "purposes": [
            {
                "key": p.key,
                "label": p.label,
                "description": p.description,
                "min_health_for_recommended": p.min_health_for_recommended,
                "min_health_for_caution": p.min_health_for_caution,
                "blocks_on_upstream_failed": p.blocks_on_upstream_failed,
                "blocks_on_upstream_warning": p.blocks_on_upstream_warning,
                "blocks_on_reconciliation_mismatch": p.blocks_on_reconciliation_mismatch,
                "supports_verified_historical_snapshot": p.supports_verified_historical_snapshot,
            }
            for p in PURPOSE_POLICIES.values()
        ]
    }


@router.get("/{asset_identifier}/assessment")
def get_purpose_trust_assessment(
    asset_identifier: str,
    purpose: str = Query(default="daily_revenue_reporting", max_length=64),
    reporting_period: str = Query(default="latest", max_length=64),
    verified_historical_snapshot: bool | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict:
    if resolve_purpose_policy(purpose) is None:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported business purpose '{purpose}'. Call /api/v1/trust/purposes for valid keys.",
        )

    try:
        _summary, assessments = _load_trust_context(db)
        recons = db.scalars(
            select(ReconciliationRecord)
            .where(ReconciliationRecord.is_latest.is_(True))
            .order_by(ReconciliationRecord.reconciled_at.desc())
        ).all()
        findings = db.scalars(select(GovernanceFinding)).all()
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable while computing purpose-aware trust assessment.",
        ) from exc

    if asset_identifier.isdigit():
        match = next((item for item in assessments if item.id == int(asset_identifier)), None)
    else:
        match = next((item for item in assessments if item.slug == asset_identifier), None)

    if match is None:
        raise HTTPException(
            status_code=404,
            detail=f"Trust assessment for asset '{asset_identifier}' was not found.",
        )

    direct_recon = next((r for r in recons if r.destination_asset_id == match.id), None)
    # Find any upstream anomaly asset reconciliation (e.g., raw_orders for daily_revenue_summary)
    adv_slugs = {adv.asset_slug for adv in match.upstream_risk_advisories}
    id_by_slug = {item.slug: item.id for item in assessments}
    upstream_ids = {id_by_slug[slug] for slug in adv_slugs if slug in id_by_slug}
    upstream_recon = next(
        (
            r
            for r in recons
            if r.destination_asset_id in upstream_ids
            and r.status in {"mismatch", "possible_business_decline", "insufficient_evidence"}
        ),
        None,
    )

    asset_findings = [f for f in findings if f.asset_id == match.id]
    latest_gov = asset_findings[-1].current_status if asset_findings else None

    return evaluate_purpose_assessment(
        assessment=match,
        purpose_key=purpose,
        reconciliation=direct_recon,
        upstream_reconciliation=upstream_recon,
        reporting_period=reporting_period,
        verified_historical_snapshot=verified_historical_snapshot,
        has_open_governance_decision=latest_gov,
    )


@router.get("/{asset_identifier}", response_model=TrustDetailResponse)
def get_asset_trust_detail(
    asset_identifier: str,
    db: Session = Depends(get_db),
) -> TrustDetailResponse:
    try:
        _summary, assessments = _load_trust_context(db)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable while retrieving asset trust assessment.",
        ) from exc

    if asset_identifier.isdigit():
        target_id = int(asset_identifier)
        match = next((item for item in assessments if item.id == target_id), None)
    else:
        match = next((item for item in assessments if item.slug == asset_identifier), None)

    if match is None:
        raise HTTPException(
            status_code=404,
            detail=f"Trust assessment for asset '{asset_identifier}' was not found.",
        )

    return TrustDetailResponse(
        assessment=match,
        scoring_rules=DEFAULT_TRUST_CONFIG.to_rules_read(),
        is_synthetic_dataset=match.is_synthetic,
    )
