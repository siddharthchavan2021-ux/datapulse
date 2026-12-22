from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.db.session import get_db
from app.models.asset import DataAsset
from app.models.governance import GovernanceDecision, GovernanceFinding
from app.schemas.governance import (
    GovernanceAuditItemRead,
    GovernanceDecisionCreate,
    GovernanceDecisionRead,
    GovernanceFacetAsset,
    GovernanceFindingDetailRead,
    GovernanceFindingListResponse,
    GovernanceFindingSummaryRead,
    GovernanceHistoryResponse,
    GovernanceSummaryCounts,
)

router = APIRouter(prefix="/governance", tags=["Governance"])

AUTH_NOTE = (
    "Reviewer names are manually entered for this prototype; user authentication and "
    "RBAC are not implemented. Human decisions do not automatically modify trust scores, "
    "monitoring checks, lineage, or RCA rankings."
)

SEVERITY_ORDER = {"critical": 0, "warning": 1, "info": 2}


def _to_summary(finding: GovernanceFinding, asset: DataAsset) -> GovernanceFindingSummaryRead:
    decisions = finding.decisions or []
    latest = GovernanceDecisionRead.model_validate(decisions[0]) if decisions else None
    return GovernanceFindingSummaryRead(
        id=finding.id,
        finding_key=finding.finding_key,
        asset_id=finding.asset_id,
        asset_slug=asset.slug,
        asset_name=asset.name,
        schema_name=asset.schema_name,
        domain=asset.domain,
        category=finding.category,
        severity=finding.severity,
        title=finding.title,
        explanation=finding.explanation,
        suggested_action=finding.suggested_action,
        source_modules=finding.source_modules or [],
        current_status=finding.current_status,
        is_automated_suggestion=finding.is_automated_suggestion,
        is_synthetic=finding.is_synthetic,
        decision_count=len(decisions),
        latest_decision=latest,
        created_at=finding.created_at,
        updated_at=finding.updated_at,
    )


def _to_detail(finding: GovernanceFinding, asset: DataAsset) -> GovernanceFindingDetailRead:
    summary = _to_summary(finding, asset)
    return GovernanceFindingDetailRead(
        **summary.model_dump(),
        evidence_snapshot=finding.evidence_snapshot or {},
        decisions=[GovernanceDecisionRead.model_validate(d) for d in (finding.decisions or [])],
    )


@router.get("/findings", response_model=GovernanceFindingListResponse)
def list_governance_findings(
    finding_status: str | None = Query(default=None, alias="status", max_length=32),
    severity: str | None = Query(default=None, max_length=24),
    asset: str | None = Query(default=None, max_length=120),
    review_state: Literal["pending", "completed"] | None = Query(default=None),
    db: Session = Depends(get_db),
) -> GovernanceFindingListResponse:
    try:
        findings = db.scalars(
            select(GovernanceFinding)
            .options(selectinload(GovernanceFinding.decisions))
            .order_by(GovernanceFinding.id)
        ).all()
        assets = db.scalars(select(DataAsset).order_by(DataAsset.name)).all()
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable while querying governance findings.",
        ) from exc

    assets_by_id = {a.id: a for a in assets}
    all_summaries = [
        _to_summary(f, assets_by_id[f.asset_id])
        for f in findings
        if f.asset_id in assets_by_id
    ]

    counts = GovernanceSummaryCounts(
        total_findings=len(all_summaries),
        pending_count=sum(1 for f in all_summaries if f.current_status == "pending"),
        completed_count=sum(1 for f in all_summaries if f.current_status != "pending"),
        approved_count=sum(1 for f in all_summaries if f.current_status == "approved"),
        rejected_count=sum(1 for f in all_summaries if f.current_status == "rejected"),
        needs_review_count=sum(1 for f in all_summaries if f.current_status == "needs_review"),
    )

    filtered = all_summaries
    if finding_status:
        filtered = [f for f in filtered if f.current_status == finding_status]
    if severity:
        filtered = [f for f in filtered if f.severity == severity]
    if asset:
        filtered = [
            f
            for f in filtered
            if (asset.isdigit() and f.asset_id == int(asset)) or f.asset_slug == asset
        ]
    if review_state == "pending":
        filtered = [f for f in filtered if f.current_status == "pending"]
    elif review_state == "completed":
        filtered = [f for f in filtered if f.current_status != "pending"]

    filtered.sort(
        key=lambda f: (
            0 if f.current_status == "pending" else 1,
            SEVERITY_ORDER.get(f.severity, 9),
            f.asset_name,
            f.title,
        )
    )

    return GovernanceFindingListResponse(
        items=filtered,
        summary=counts,
        assets=[GovernanceFacetAsset(slug=a.slug, name=a.name) for a in assets],
        severities=["critical", "warning", "info"],
        statuses=["pending", "needs_review", "approved", "rejected"],
        auth_note=AUTH_NOTE,
        is_synthetic_dataset=any(f.is_synthetic for f in all_summaries)
        if all_summaries
        else True,
    )


@router.get("/history", response_model=GovernanceHistoryResponse)
def get_governance_history(
    asset: str | None = Query(default=None, max_length=120),
    decision: str | None = Query(default=None, max_length=32),
    limit: int = Query(default=100, ge=1, le=250),
    db: Session = Depends(get_db),
) -> GovernanceHistoryResponse:
    try:
        rows = db.scalars(
            select(GovernanceDecision).order_by(
                GovernanceDecision.decided_at.desc(), GovernanceDecision.id.desc()
            )
        ).all()
        findings = db.scalars(select(GovernanceFinding)).all()
        assets = db.scalars(select(DataAsset)).all()
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable while querying governance review history.",
        ) from exc

    findings_by_id = {f.id: f for f in findings}
    assets_by_id = {a.id: a for a in assets}

    items: list[GovernanceAuditItemRead] = []
    for row in rows:
        finding = findings_by_id.get(row.finding_id)
        if not finding:
            continue
        asset_obj = assets_by_id.get(finding.asset_id)
        if not asset_obj:
            continue
        if asset and not (
            (asset.isdigit() and asset_obj.id == int(asset)) or asset_obj.slug == asset
        ):
            continue
        if decision and row.decision != decision:
            continue
        items.append(
            GovernanceAuditItemRead(
                id=row.id,
                finding_id=finding.id,
                finding_title=finding.title,
                asset_slug=asset_obj.slug,
                asset_name=asset_obj.name,
                decision=row.decision,
                reviewer_name=row.reviewer_name,
                reviewer_note=row.reviewer_note,
                decided_at=row.decided_at,
                is_human_decision=row.is_human_decision,
            )
        )

    return GovernanceHistoryResponse(
        items=items[:limit],
        total=len(items),
        auth_note=AUTH_NOTE,
        is_synthetic_dataset=True,
    )


@router.get("/findings/{finding_id}", response_model=GovernanceFindingDetailRead)
def get_governance_finding_detail(
    finding_id: int,
    db: Session = Depends(get_db),
) -> GovernanceFindingDetailRead:
    if finding_id <= 0:
        raise HTTPException(status_code=422, detail="Finding ID must be a positive integer.")
    try:
        finding = db.scalars(
            select(GovernanceFinding)
            .options(selectinload(GovernanceFinding.decisions))
            .where(GovernanceFinding.id == finding_id)
        ).first()
        if finding is None:
            raise HTTPException(
                status_code=404,
                detail=f"Governance finding {finding_id} was not found.",
            )
        asset = db.scalars(select(DataAsset).where(DataAsset.id == finding.asset_id)).first()
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable while retrieving governance finding.",
        ) from exc

    if asset is None:
        raise HTTPException(status_code=404, detail="Associated data asset was not found.")
    return _to_detail(finding, asset)


@router.post(
    "/findings/{finding_id}/decisions",
    response_model=GovernanceFindingDetailRead,
    status_code=status.HTTP_201_CREATED,
)
def submit_governance_decision(
    finding_id: int,
    payload: GovernanceDecisionCreate,
    db: Session = Depends(get_db),
) -> GovernanceFindingDetailRead:
    if finding_id <= 0:
        raise HTTPException(status_code=422, detail="Finding ID must be a positive integer.")
    try:
        finding = db.scalars(
            select(GovernanceFinding)
            .options(selectinload(GovernanceFinding.decisions))
            .where(GovernanceFinding.id == finding_id)
        ).first()
        if finding is None:
            raise HTTPException(
                status_code=404,
                detail=f"Governance finding {finding_id} was not found.",
            )

        now_utc = datetime.now(timezone.utc)
        new_decision = GovernanceDecision(
            finding_id=finding.id,
            decision=payload.decision,
            reviewer_name=payload.reviewer_name,
            reviewer_note=payload.reviewer_note,
            decided_at=now_utc,
            is_human_decision=True,
        )
        db.add(new_decision)
        # Update only the finding's review status; NEVER alter trust scores or monitors!
        finding.current_status = payload.decision
        finding.updated_at = now_utc
        db.commit()

        refreshed = db.scalars(
            select(GovernanceFinding)
            .options(selectinload(GovernanceFinding.decisions))
            .where(GovernanceFinding.id == finding_id)
        ).first()
        asset = db.scalars(select(DataAsset).where(DataAsset.id == finding.asset_id)).first()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="Database unavailable while saving governance review decision.",
        ) from exc

    if refreshed is None or asset is None:
        raise HTTPException(status_code=404, detail="Governance finding was not found.")
    return _to_detail(refreshed, asset)
