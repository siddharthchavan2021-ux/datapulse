"""API endpoints for selecting and previewing scenario-based synthetic datasets."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query

router = APIRouter(prefix="/datasets", tags=["Datasets"])

DATA_ROOT = Path(__file__).resolve().parents[3] / "data"
BASELINE_DIR = DATA_ROOT / "baseline"
SCENARIOS_DIR = DATA_ROOT / "scenarios"

SCENARIO_ORDER = [
    "baseline",
    "stale_data",
    "missing_records",
    "duplicate_records",
    "schema_change",
    "invalid_values",
    "pipeline_failure",
]

_ACTIVE_SCENARIO_ID = "baseline"


def _scenario_dir(scenario_id: str) -> Path:
    if scenario_id == "baseline":
        return BASELINE_DIR
    return SCENARIOS_DIR / scenario_id


def _load_manifest(scenario_id: str) -> dict:
    manifest_path = _scenario_dir(scenario_id) / "manifest.json"
    if not manifest_path.exists():
        raise HTTPException(status_code=404, detail=f"Scenario '{scenario_id}' not found.")
    return json.loads(manifest_path.read_text(encoding="utf-8"))


@router.get("/scenarios")
def list_scenarios():
    items = []
    for sid in SCENARIO_ORDER:
        manifest_path = _scenario_dir(sid) / "manifest.json"
        if manifest_path.exists():
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            data["is_active"] = sid == _ACTIVE_SCENARIO_ID
            items.append(data)
    return {"active_scenario_id": _ACTIVE_SCENARIO_ID, "items": items, "total": len(items)}


@router.get("/scenarios/{scenario_id}/preview")
def preview_scenario_dataset(
    scenario_id: str,
    table: str | None = Query(default=None),
    limit: int = Query(default=15, ge=1, le=50),
):
    manifest = _load_manifest(scenario_id)
    folder = _scenario_dir(scenario_id)

    target_table = table or manifest["primary_table"]
    if target_table not in manifest["tables"]:
        raise HTTPException(
            status_code=400,
            detail=f"Table '{target_table}' is not part of scenario '{scenario_id}'.",
        )

    csv_path = folder / f"{target_table}.csv"
    if not csv_path.exists():
        raise HTTPException(status_code=404, detail=f"CSV file '{target_table}.csv' not found.")

    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        columns = list(reader.fieldnames or [])
        all_rows = list(reader)

    log_path = folder / "execution_log.json"
    execution_log = json.loads(log_path.read_text(encoding="utf-8")) if log_path.exists() else None

    return {
        "scenario": manifest,
        "table": target_table,
        "columns": columns,
        "rows": all_rows[:limit],
        "total_rows": len(all_rows),
        "execution_log": execution_log,
        "is_active": scenario_id == _ACTIVE_SCENARIO_ID,
    }


@router.post("/scenarios/{scenario_id}/activate")
def activate_scenario(scenario_id: str):
    global _ACTIVE_SCENARIO_ID
    manifest = _load_manifest(scenario_id)
    _ACTIVE_SCENARIO_ID = scenario_id
    return {
        "active_scenario_id": _ACTIVE_SCENARIO_ID,
        "scenario": manifest,
        "message": f"Selected dataset scenario '{manifest['name']}' ({', '.join(manifest['tables'])}).",
    }
