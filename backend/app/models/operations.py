from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class SimulationState(Base):
    """Singleton state row driving reproducible backend-persisted demo simulations."""

    __tablename__ = "simulation_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    mode: Mapped[str] = mapped_column(String(40), nullable=False, default="failure")
    active_batch_id: Mapped[str] = mapped_column(String(80), nullable=False, default="BATCH-SEED-001")
    active_incident_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    run_sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    incident_sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    summary_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class IncidentOccurrence(Base):
    """Persistent unique incident occurrence supporting lifecycle and history."""

    __tablename__ = "incident_occurrences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    incident_code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    incident_type: Mapped[str] = mapped_column(String(64), nullable=False, default="operational_anomaly")
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    originating_asset_id: Mapped[int] = mapped_column(
        ForeignKey("data_assets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    severity: Mapped[str] = mapped_column(String(24), nullable=False, default="critical")
    status: Mapped[str] = mapped_column(String(24), nullable=False, index=True, default="OPEN")
    simulation_mode: Mapped[str] = mapped_column(String(40), nullable=False, default="pipeline_failure")
    batch_id: Mapped[str] = mapped_column(String(80), nullable=False, default="BATCH-SEED-001")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, index=True, default=True)
    affected_asset_slugs: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    ranked_candidates_snapshot: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    evidence_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    reconciliation_summary: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    timeline_events: Mapped[list["IncidentTimelineEvent"]] = relationship(
        back_populates="incident",
        cascade="all, delete-orphan",
        order_by="IncidentTimelineEvent.occurred_at.asc(), IncidentTimelineEvent.id.asc()",
    )


class IncidentTimelineEvent(Base):
    """Append-only chronological lifecycle event for an incident occurrence."""

    __tablename__ = "incident_timeline_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    incident_id: Mapped[int] = mapped_column(
        ForeignKey("incident_occurrences.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(48), nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    detail: Mapped[str] = mapped_column(Text, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)

    incident: Mapped["IncidentOccurrence"] = relationship(back_populates="timeline_events")


class ReconciliationRecord(Base):
    """Source-to-destination batch reconciliation observation."""

    __tablename__ = "reconciliation_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    batch_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    pipeline_run_id: Mapped[str] = mapped_column(String(80), nullable=False)
    reporting_interval: Mapped[str] = mapped_column(String(80), nullable=False)
    source_reporting_interval: Mapped[str] = mapped_column(String(80), nullable=False)
    source_asset_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_assets.id", ondelete="SET NULL"), nullable=True
    )
    source_label: Mapped[str] = mapped_column(String(140), nullable=False)
    destination_asset_id: Mapped[int] = mapped_column(
        ForeignKey("data_assets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    historical_baseline_count: Mapped[float | None] = mapped_column(Float, nullable=True)
    source_record_count: Mapped[float | None] = mapped_column(Float, nullable=True)
    expected_destination_count: Mapped[float | None] = mapped_column(Float, nullable=True)
    destination_record_count: Mapped[float | None] = mapped_column(Float, nullable=True)
    duplicate_record_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    source_total_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    destination_total_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    transformation_rule: Mapped[str] = mapped_column(Text, nullable=False)
    discrepancy_count: Mapped[float | None] = mapped_column(Float, nullable=True)
    reconciliation_rate_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    amount_discrepancy: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    diagnosis_label: Mapped[str] = mapped_column(String(120), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    scenario_tag: Mapped[str] = mapped_column(String(64), nullable=False, default="seed_baseline")
    is_latest: Mapped[bool] = mapped_column(Boolean, nullable=False, index=True, default=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    reconciled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
