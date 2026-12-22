from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class GovernanceFinding(Base):
    __tablename__ = "governance_findings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    finding_key: Mapped[str] = mapped_column(String(140), unique=True, index=True, nullable=False)
    asset_id: Mapped[int] = mapped_column(
        ForeignKey("data_assets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    incident_occurrence_id: Mapped[int | None] = mapped_column(
        ForeignKey("incident_occurrences.id", ondelete="SET NULL"), nullable=True, index=True
    )
    category: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    severity: Mapped[str] = mapped_column(String(24), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_snapshot: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    suggested_action: Mapped[str] = mapped_column(Text, nullable=False)
    source_modules: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    current_status: Mapped[str] = mapped_column(
        String(32), default="pending", index=True, nullable=False
    )
    is_automated_suggestion: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    decisions: Mapped[list["GovernanceDecision"]] = relationship(
        back_populates="finding",
        cascade="all, delete-orphan",
        order_by="GovernanceDecision.decided_at.desc(), GovernanceDecision.id.desc()",
    )


class GovernanceDecision(Base):
    """Append-only human review decision record (never overwritten on re-review)."""

    __tablename__ = "governance_decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    finding_id: Mapped[int] = mapped_column(
        ForeignKey("governance_findings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    decision: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    reviewer_name: Mapped[str] = mapped_column(String(120), nullable=False)
    reviewer_note: Mapped[str] = mapped_column(Text, nullable=False)
    decided_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    is_human_decision: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    finding: Mapped["GovernanceFinding"] = relationship(back_populates="decisions")
