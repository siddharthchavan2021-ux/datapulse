from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.db.session import get_db
from app.models.asset import DataAsset
from app.models.governance import GovernanceFinding
from app.models.operations import IncidentOccurrence

router = APIRouter(prefix="/incidents", tags=["Incident History"])


def _serialize_incident(
    inc: IncidentOccurrence,
    assets_by_id: dict[int, DataAsset],
    findings: list[GovernanceFinding],
    include_details: bool = False,
) -> dict:
    origin = assets_by_id.get(inc.originating_asset_id)
    base = {
        "id": inc.id,
        "incident_code": inc.incident_code,
        "incident_type": inc.incident_type,
        "title": inc.title,
        "originating_asset_slug": origin.slug if origin else "",
        "originating_asset_name": origin.name if origin else "",
        "severity": inc.severity,
        "status": inc.status,
        "is_active": inc.is_active,
        "simulation_mode": inc.simulation_mode,
        "batch_id": inc.batch_id,
        "affected_asset_slugs": inc.affected_asset_slugs or [],
        "reconciliation_summary": inc.reconciliation_summary,
        "detected_at": inc.detected_at,
        "resolved_at": inc.resolved_at,
        "is_synthetic": inc.is_synthetic,
        "linked_finding_count": len(findings),
    }
    if include_details:
        base["ranked_candidates_snapshot"] = inc.ranked_candidates_snapshot or []
        base["evidence_snapshot"] = inc.evidence_snapshot or {}
        base["timeline"] = [
            {
                "id": ev.id,
                "event_type": ev.event_type,
                "title": ev.title,
                "detail": ev.detail,
                "occurred_at": ev.occurred_at,
            }
            for ev in inc.timeline_events
        ]
        base["linked_findings"] = [
            {
                "id": f.id,
                "finding_key": f.finding_key,
                "title": f.title,
                "severity": f.severity,
                "current_status": f.current_status,
                "decision_count": len(f.decisions or []),
            }
            for f in findings
        ]
    return base


@router.get("")
def list_incident_occurrences(
    active_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> dict:
    try:
        assets_by_id = {a.id: a for a in db.scalars(select(DataAsset)).all()}
        stmt = (
            select(IncidentOccurrence)
            .options(selectinload(IncidentOccurrence.timeline_events))
            .order_by(IncidentOccurrence.is_active.desc(), IncidentOccurrence.detected_at.desc())
        )
        if active_only:
            stmt = stmt.where(IncidentOccurrence.is_active.is_(True))
        incidents = db.scalars(stmt).all()
        all_findings = db.scalars(
            select(GovernanceFinding).options(selectinload(GovernanceFinding.decisions))
        ).all()
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503, detail="Database unavailable while querying incident history."
        ) from exc

    findings_by_inc: dict[int, list[GovernanceFinding]] = {}
    for f in all_findings:
        if f.incident_occurrence_id is not None:
            findings_by_inc.setdefault(f.incident_occurrence_id, []).append(f)

    items = [
        _serialize_incident(inc, assets_by_id, findings_by_inc.get(inc.id, []), include_details=False)
        for inc in incidents
    ]
    return {
        "items": items,
        "total": len(items),
        "active_count": sum(1 for i in items if i["is_active"]),
        "is_synthetic_dataset": True,
    }


@router.get("/{incident_code}")
def get_incident_occurrence(
    incident_code: str,
    db: Session = Depends(get_db),
) -> dict:
    try:
        assets_by_id = {a.id: a for a in db.scalars(select(DataAsset)).all()}
        inc = db.scalars(
            select(IncidentOccurrence)
            .options(selectinload(IncidentOccurrence.timeline_events))
            .where(IncidentOccurrence.incident_code == incident_code)
        ).first()
        if inc is None:
            raise HTTPException(
                status_code=404, detail=f"Incident '{incident_code}' was not found."
            )
        findings = db.scalars(
            select(GovernanceFinding)
            .options(selectinload(GovernanceFinding.decisions))
            .where(GovernanceFinding.incident_occurrence_id == inc.id)
        ).all()
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503, detail="Database unavailable while loading incident details."
        ) from exc

    return _serialize_incident(inc, assets_by_id, list(findings), include_details=True)
