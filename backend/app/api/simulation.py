from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.simulation_service import (
    get_simulation_status,
    recover_pipeline,
    reset_demo_state,
    simulate_failure_scenario,
    simulate_normal_operation,
)

router = APIRouter(prefix="/simulation", tags=["Simulation"])


class FailureSimulationRequest(BaseModel):
    scenario: Literal["pipeline_failure", "business_decline", "source_unavailable"] = (
        "pipeline_failure"
    )


class ResetSimulationRequest(BaseModel):
    confirm: bool = False


@router.get("/status")
def read_simulation_status(db: Session = Depends(get_db)) -> dict:
    try:
        return get_simulation_status(db)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503, detail="Database unavailable while reading simulation status."
        ) from exc


@router.post("/normal")
def run_normal_operation(db: Session = Depends(get_db)) -> dict:
    try:
        return simulate_normal_operation(db)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=503, detail="Database unavailable while simulating normal operation."
        ) from exc


@router.post("/failure")
def run_failure_simulation(
    payload: FailureSimulationRequest | None = None,
    db: Session = Depends(get_db),
) -> dict:
    scenario = payload.scenario if payload is not None else "pipeline_failure"
    try:
        return simulate_failure_scenario(db, scenario=scenario)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=503, detail="Database unavailable while injecting failure scenario."
        ) from exc


@router.post("/recover")
def run_pipeline_recovery(db: Session = Depends(get_db)) -> dict:
    try:
        return recover_pipeline(db)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=503, detail="Database unavailable while recovering simulated pipeline."
        ) from exc


@router.post("/reset")
def run_demo_reset(
    payload: ResetSimulationRequest | None = None,
    db: Session = Depends(get_db),
) -> dict:
    confirmed = payload.confirm if payload is not None else False
    try:
        return reset_demo_state(db, confirm=confirmed)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=503, detail="Database unavailable while resetting demo state."
        ) from exc
