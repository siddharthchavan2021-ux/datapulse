"""Safe, idempotent, non-destructive schema migration helpers."""

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine


def apply_safe_migrations(engine: Engine) -> None:
    """Add newly introduced nullable columns on existing tables without dropping data."""
    inspector = inspect(engine)
    if "governance_findings" in inspector.get_table_names():
        existing_cols = {col["name"] for col in inspector.get_columns("governance_findings")}
        if "incident_occurrence_id" not in existing_cols:
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "ALTER TABLE governance_findings "
                        "ADD COLUMN incident_occurrence_id INTEGER "
                        "REFERENCES incident_occurrences(id) ON DELETE SET NULL"
                    )
                )
