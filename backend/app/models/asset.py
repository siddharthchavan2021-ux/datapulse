from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class DataAsset(Base):
    __tablename__ = "data_assets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    schema_name: Mapped[str] = mapped_column(String(120), nullable=False)
    asset_type: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    domain: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    technical_description: Mapped[str] = mapped_column(Text, nullable=False)
    business_description: Mapped[str] = mapped_column(Text, nullable=False)
    owner: Mapped[str] = mapped_column(String(140), nullable=False)
    source_system: Mapped[str] = mapped_column(String(140), nullable=False)
    update_frequency: Mapped[str] = mapped_column(String(80), nullable=False)
    tags: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    columns: Mapped[list["AssetColumn"]] = relationship(
        back_populates="asset",
        cascade="all, delete-orphan",
        order_by="AssetColumn.ordinal_position",
    )
    upstream_edges: Mapped[list["AssetLineage"]] = relationship(
        foreign_keys="AssetLineage.downstream_asset_id",
        back_populates="downstream_asset",
        cascade="all, delete-orphan",
    )
    downstream_edges: Mapped[list["AssetLineage"]] = relationship(
        foreign_keys="AssetLineage.upstream_asset_id",
        back_populates="upstream_asset",
        cascade="all, delete-orphan",
    )


class AssetColumn(Base):
    __tablename__ = "asset_columns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    asset_id: Mapped[int] = mapped_column(
        ForeignKey("data_assets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    ordinal_position: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    data_type: Mapped[str] = mapped_column(String(60), nullable=False)
    is_nullable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_primary_key: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)

    asset: Mapped["DataAsset"] = relationship(back_populates="columns")


class AssetLineage(Base):
    __tablename__ = "asset_lineage"
    __table_args__ = (
        UniqueConstraint("upstream_asset_id", "downstream_asset_id", name="uq_lineage_edge"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    upstream_asset_id: Mapped[int] = mapped_column(
        ForeignKey("data_assets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    downstream_asset_id: Mapped[int] = mapped_column(
        ForeignKey("data_assets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    relationship_type: Mapped[str] = mapped_column(String(60), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)

    upstream_asset: Mapped["DataAsset"] = relationship(
        foreign_keys=[upstream_asset_id], back_populates="downstream_edges"
    )
    downstream_asset: Mapped["DataAsset"] = relationship(
        foreign_keys=[downstream_asset_id], back_populates="upstream_edges"
    )
