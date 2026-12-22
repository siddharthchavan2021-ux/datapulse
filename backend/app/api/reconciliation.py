from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.asset import DataAsset
from app.models.operations import ReconciliationRecord
from app.services.reconciliation_engine import ReconciliationInput, evaluate_reconciliation

router = APIRouter(prefix="/reconciliation", tags=["Reconciliation"])


class ReconciliationEvaluateRequest(BaseModel):
    source_label: str
    destination_label: str
    reporting_interval: str
    source_reporting_interval: str
    source_record_count: float | None = None
    destination_record_count: float | None = None
    expected_destination_count: float | None = None
    historical_baseline_count: float | None = None
    transformation_rule: str = "1:1 ingestion copy (no filtering)"
    duplicate_record_count: int = 0
    source_total_amount: float | None = None
    destination_total_amount: float | None = None


@router.get("")
def list_reconciliation_records(
    destination: str | None = Query(default=None, max_length=120),
    status: str | None = Query(default=None, max_length=48),
    latest_only: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> dict:
    try:
        assets = {a.id: a for a in db.scalars(select(DataAsset)).all()}
        stmt = select(ReconciliationRecord).order_by(
            ReconciliationRecord.reconciled_at.desc(), ReconciliationRecord.id.desc()
        )
        if latest_only:
            stmt = stmt.where(ReconciliationRecord.is_latest.is_(True))
        if status:
            stmt = stmt.where(ReconciliationRecord.status == status)
        rows = db.scalars(stmt).all()
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable while querying reconciliation records.",
        ) from exc

    items = []
    for row in rows:
        dest = assets.get(row.destination_asset_id)
        if dest is None:
            continue
        if destination and dest.slug != destination and str(dest.id) != destination:
            continue
        src = assets.get(row.source_asset_id) if row.source_asset_id else None
        items.append(
            {
                "id": row.id,
                "batch_id": row.batch_id,
                "pipeline_run_id": row.pipeline_run_id,
                "reporting_interval": row.reporting_interval,
                "source_reporting_interval": row.source_reporting_interval,
                "source_slug": src.slug if src else None,
                "source_label": row.source_label,
                "destination_slug": dest.slug,
                "destination_name": dest.name,
                "historical_baseline_count": row.historical_baseline_count,
                "source_record_count": row.source_record_count,
                "expected_destination_count": row.expected_destination_count,
                "destination_record_count": row.destination_record_count,
                "duplicate_record_count": row.duplicate_record_count,
                "source_total_amount": row.source_total_amount,
                "destination_total_amount": row.destination_total_amount,
                "amount_discrepancy": row.amount_discrepancy,
                "transformation_rule": row.transformation_rule,
                "discrepancy_count": row.discrepancy_count,
                "reconciliation_rate_pct": row.reconciliation_rate_pct,
                "status": row.status,
                "diagnosis_label": row.diagnosis_label,
                "explanation": row.explanation,
                "scenario_tag": row.scenario_tag,
                "is_latest": row.is_latest,
                "is_synthetic": row.is_synthetic,
                "reconciled_at": row.reconciled_at,
            }
        )

    limited = items[:limit]
    return {
        "items": limited,
        "total": len(items),
        "is_synthetic_dataset": True,
    }


@router.post("/evaluate")
def evaluate_custom_reconciliation(payload: ReconciliationEvaluateRequest) -> dict:
    evaluation = evaluate_reconciliation(
        ReconciliationInput(
            source_label=payload.source_label,
            destination_label=payload.destination_label,
            reporting_interval=payload.reporting_interval,
            source_reporting_interval=payload.source_reporting_interval,
            source_record_count=payload.source_record_count,
            destination_record_count=payload.destination_record_count,
            expected_destination_count=payload.expected_destination_count,
            historical_baseline_count=payload.historical_baseline_count,
            transformation_rule=payload.transformation_rule,
            duplicate_record_count=payload.duplicate_record_count,
            source_total_amount=payload.source_total_amount,
            destination_total_amount=payload.destination_total_amount,
        )
    )
    return {
        "expected_destination_count": evaluation.expected_destination_count,
        "discrepancy_count": evaluation.discrepancy_count,
        "reconciliation_rate_pct": evaluation.reconciliation_rate_pct,
        "amount_discrepancy": evaluation.amount_discrepancy,
        "status": evaluation.status,
        "diagnosis_label": evaluation.diagnosis_label,
        "explanation": evaluation.explanation,
    }
