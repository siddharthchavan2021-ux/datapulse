from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class MonitorConfig(Base):
    __tablename__ = "monitor_configs"
    __table_args__ = (
        UniqueConstraint("asset_id", "signal_type", name="uq_asset_signal_config"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    asset_id: Mapped[int] = mapped_column(
        ForeignKey("data_assets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    signal_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    expected_value: Mapped[float] = mapped_column(Float, nullable=False)
    expected_unit: Mapped[str] = mapped_column(String(24), nullable=False)
    warning_threshold: Mapped[float] = mapped_column(Float, nullable=False)
    failure_threshold: Mapped[float] = mapped_column(Float, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    results: Mapped[list["MonitoringCheckResult"]] = relationship(
        back_populates="config",
        cascade="all, delete-orphan",
    )


class MonitoringCheckResult(Base):
    __tablename__ = "monitoring_check_results"
    __table_args__ = (
        UniqueConstraint("config_id", "run_key", name="uq_monitor_config_run_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    asset_id: Mapped[int] = mapped_column(
        ForeignKey("data_assets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    config_id: Mapped[int] = mapped_column(
        ForeignKey("monitor_configs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    run_key: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    signal_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    expected_value: Mapped[float] = mapped_column(Float, nullable=False)
    observed_value: Mapped[float] = mapped_column(Float, nullable=False)
    expected_unit: Mapped[str] = mapped_column(String(24), nullable=False)
    deviation_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    scenario_tag: Mapped[str] = mapped_column(String(80), nullable=False, default="normal")
    is_injected_issue: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )

    config: Mapped["MonitorConfig"] = relationship(back_populates="results")
