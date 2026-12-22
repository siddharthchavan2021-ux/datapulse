from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.db.session import get_db
from app.models.asset import AssetLineage, DataAsset
from app.models.observability import MonitoringCheckResult
from app.models.operations import IncidentOccurrence, ReconciliationRecord
from app.schemas.rca import RcaIncidentDetailResponse, RcaIncidentListResponse
from app.services.rca_engine import METHODOLOGY_NOTE, NON_CAUSATION_DISCLAIMER, build_rca_investigations

router = APIRouter(prefix="/rca", tags=["Root Cause Analysis"])


def _load_investigations(db: Session) -> list[RcaIncidentDetailResponse]:
    assets = db.scalars(select(DataAsset).order_by(DataAsset.id)).all()
    edges = db.scalars(select(AssetLineage).order_by(AssetLineage.id)).all()
    results = db.scalars(
        select(MonitoringCheckResult).order_by(
            MonitoringCheckResult.detected_at.asc(), MonitoringCheckResult.id.asc()
        )
    ).all()
    return build_rca_investigations(assets, edges, results)


@router.get("/incidents", response_model=RcaIncidentListResponse)
def list_rca_incidents(db: Session = Depends(get_db)) -> RcaIncidentListResponse:
    try:
        investigations = _load_investigations(db)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable while deriving root cause investigations.",
        ) from exc

    summaries = [item.incident for item in investigations]
    return RcaIncidentListResponse(
        incidents=summaries,
        total=len(summaries),
        is_synthetic_dataset=any(s.is_synthetic_dataset for s in summaries) if summaries else True,
        methodology_note=METHODOLOGY_NOTE,
    )


@router.get("/incidents/{incident_id}", response_model=RcaIncidentDetailResponse)
def get_rca_incident_detail(
    incident_id: str,
    db: Session = Depends(get_db),
) -> RcaIncidentDetailResponse:
    try:
        investigations = _load_investigations(db)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable while loading root cause investigation details.",
        ) from exc

    match = next(
        (item for item in investigations if item.incident.incident_id == incident_id),
        None,
    )
    if match is None:
        raise HTTPException(
            status_code=404,
            detail=f"RCA investigation '{incident_id}' was not found.",
        )
    return match


@router.get("/analysis/{incident_code}")
def get_enriched_rca_analysis(
    incident_code: str,
    db: Session = Depends(get_db),
) -> dict:
    """Return reconciliation-aware RCA evidence (supporting, contradicting, missing) for a persisted incident."""
    try:
        inc = db.scalars(
            select(IncidentOccurrence)
            .options(selectinload(IncidentOccurrence.timeline_events))
            .where(IncidentOccurrence.incident_code == incident_code)
        ).first()
        if inc is None:
            raise HTTPException(status_code=404, detail=f"Incident '{incident_code}' was not found.")
        recon = db.scalars(
            select(ReconciliationRecord)
            .where(ReconciliationRecord.batch_id == inc.batch_id)
            .order_by(ReconciliationRecord.id.asc())
        ).first()
        assets = {a.id: a for a in db.scalars(select(DataAsset)).all()}
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503, detail="Database unavailable while loading enriched RCA analysis."
        ) from exc

    origin = assets.get(inc.originating_asset_id)
    supporting: list[str] = []
    contradicting: list[str] = []
    missing: list[str] = []

    if inc.simulation_mode == "pipeline_failure":
        supporting.extend(
            [
                "Observed order volume dropped substantially below baseline (~82.7% decline).",
                "Freshness lag exceeds configured SLA and failure thresholds.",
                "Downstream dependency stg_orders_enriched shows a correlated freshness warning.",
            ]
        )
        missing.append("Raw CDC connector stack traces and warehouse job logs are not ingested yet.")
    elif inc.simulation_mode == "business_decline":
        supporting.append("Volume is substantially below historical baseline.")
        contradicting.extend(
            [
                "Freshness remains within configured target SLA (no stalled ingestion delay).",
                "Source and destination record counts match at 100.00% — contradicts incomplete ingestion.",
            ]
        )
        missing.append("External storefront traffic, promotion calendar, and outage telemetry are unavailable.")
    elif inc.simulation_mode == "source_unavailable":
        supporting.append("Destination volume and freshness anomalies are observed.")
        missing.extend(
            [
                "Source record count is unavailable for this batch — cannot distinguish source drop from ingestion failure.",
                "Upstream OLTP availability telemetry is not connected.",
            ]
        )

    if recon is not None:
        if recon.status == "mismatch":
            supporting.append(
                f"Reconciliation mismatch ({recon.batch_id}): source {recon.source_record_count:,.0f} vs. "
                f"destination {recon.destination_record_count:,.0f} ({recon.reconciliation_rate_pct:.2f}% reconciled)."
            )
        elif recon.status == "possible_business_decline":
            contradicting.append(
                f"Reconciliation matched ({recon.batch_id}): {recon.diagnosis_label}."
            )
        elif recon.status == "insufficient_evidence":
            missing.append(
                f"Reconciliation incomplete ({recon.batch_id}): {recon.explanation}"
            )

    plausibility_tier = (
        "Low"
        if inc.simulation_mode in {"business_decline", "source_unavailable"}
        else "High"
    )
    likely_hypothesis = (
        "Possible genuine source/business volume decline (ingestion failure contradicted)"
        if inc.simulation_mode == "business_decline"
        else (
            "Undetermined — insufficient source evidence"
            if inc.simulation_mode == "source_unavailable"
            else f"Plausible {origin.name if origin else 'order'} ingestion disruption"
        )
    )

    return {
        "incident_code": inc.incident_code,
        "title": inc.title,
        "status": inc.status,
        "severity": inc.severity,
        "simulation_mode": inc.simulation_mode,
        "batch_id": inc.batch_id,
        "detected_at": inc.detected_at,
        "resolved_at": inc.resolved_at,
        "origin_slug": origin.slug if origin else "",
        "origin_name": origin.name if origin else "",
        "likely_hypothesis": likely_hypothesis,
        "plausibility_level": plausibility_tier,
        "supporting_evidence": supporting,
        "contradicting_evidence": contradicting,
        "missing_evidence": missing,
        "disclaimer": NON_CAUSATION_DISCLAIMER,
        "reconciliation": {
            "batch_id": recon.batch_id,
            "status": recon.status,
            "diagnosis_label": recon.diagnosis_label,
            "source_record_count": recon.source_record_count,
            "expected_destination_count": recon.expected_destination_count,
            "destination_record_count": recon.destination_record_count,
            "discrepancy_count": recon.discrepancy_count,
            "reconciliation_rate_pct": recon.reconciliation_rate_pct,
            "explanation": recon.explanation,
        }
        if recon is not None
        else None,
        "timeline": [
            {
                "id": ev.id,
                "event_type": ev.event_type,
                "title": ev.title,
                "detail": ev.detail,
                "occurred_at": ev.occurred_at,
            }
            for ev in inc.timeline_events
        ],
    }
