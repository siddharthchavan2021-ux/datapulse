from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.db.session import get_db
from app.models.asset import AssetLineage, DataAsset
from app.schemas.asset import (
    AssetColumnRead,
    AssetDetailRead,
    AssetLineageRef,
    AssetListResponse,
    AssetSummaryRead,
)

router = APIRouter(prefix="/assets", tags=["Data Discovery"])


def _load_asset_query():
    return select(DataAsset).options(
        selectinload(DataAsset.columns),
        selectinload(DataAsset.upstream_edges).selectinload(AssetLineage.upstream_asset),
        selectinload(DataAsset.downstream_edges).selectinload(AssetLineage.downstream_asset),
    )


def _to_summary(asset: DataAsset) -> AssetSummaryRead:
    return AssetSummaryRead(
        id=asset.id,
        slug=asset.slug,
        name=asset.name,
        schema_name=asset.schema_name,
        asset_type=asset.asset_type,
        domain=asset.domain,
        business_description=asset.business_description,
        owner=asset.owner,
        source_system=asset.source_system,
        update_frequency=asset.update_frequency,
        tags=asset.tags or [],
        is_synthetic=asset.is_synthetic,
        column_count=len(asset.columns),
        upstream_count=len(asset.upstream_edges),
        downstream_count=len(asset.downstream_edges),
        updated_at=asset.updated_at,
    )


def _to_detail(asset: DataAsset) -> AssetDetailRead:
    upstream = [
        AssetLineageRef(
            id=edge.upstream_asset.id,
            slug=edge.upstream_asset.slug,
            name=edge.upstream_asset.name,
            schema_name=edge.upstream_asset.schema_name,
            asset_type=edge.upstream_asset.asset_type,
            domain=edge.upstream_asset.domain,
            relationship_type=edge.relationship_type,
            description=edge.description,
        )
        for edge in sorted(asset.upstream_edges, key=lambda item: item.upstream_asset.name)
    ]
    downstream = [
        AssetLineageRef(
            id=edge.downstream_asset.id,
            slug=edge.downstream_asset.slug,
            name=edge.downstream_asset.name,
            schema_name=edge.downstream_asset.schema_name,
            asset_type=edge.downstream_asset.asset_type,
            domain=edge.downstream_asset.domain,
            relationship_type=edge.relationship_type,
            description=edge.description,
        )
        for edge in sorted(asset.downstream_edges, key=lambda item: item.downstream_asset.name)
    ]
    return AssetDetailRead(
        id=asset.id,
        slug=asset.slug,
        name=asset.name,
        schema_name=asset.schema_name,
        asset_type=asset.asset_type,
        domain=asset.domain,
        technical_description=asset.technical_description,
        business_description=asset.business_description,
        owner=asset.owner,
        source_system=asset.source_system,
        update_frequency=asset.update_frequency,
        tags=asset.tags or [],
        is_synthetic=asset.is_synthetic,
        columns=[AssetColumnRead.model_validate(col) for col in asset.columns],
        upstream=upstream,
        downstream=downstream,
        created_at=asset.created_at,
        updated_at=asset.updated_at,
    )


@router.get("", response_model=AssetListResponse)
def list_assets(
    search: str | None = Query(default=None, max_length=120),
    domain: str | None = Query(default=None, max_length=80),
    asset_type: str | None = Query(default=None, max_length=40),
    db: Session = Depends(get_db),
) -> AssetListResponse:
    try:
        all_facets = db.execute(select(DataAsset.domain, DataAsset.asset_type)).all()
        domains = sorted({row[0] for row in all_facets})
        asset_types = sorted({row[1] for row in all_facets})

        stmt = _load_asset_query().order_by(DataAsset.domain, DataAsset.name)
        if domain:
            stmt = stmt.where(DataAsset.domain == domain)
        if asset_type:
            stmt = stmt.where(DataAsset.asset_type == asset_type)
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    DataAsset.name.ilike(pattern),
                    DataAsset.schema_name.ilike(pattern),
                    DataAsset.owner.ilike(pattern),
                    DataAsset.source_system.ilike(pattern),
                    DataAsset.business_description.ilike(pattern),
                    DataAsset.technical_description.ilike(pattern),
                )
            )

        assets = db.scalars(stmt).all()
        items = [_to_summary(asset) for asset in assets]
        return AssetListResponse(
            items=items,
            total=len(items),
            domains=domains,
            asset_types=asset_types,
            is_synthetic_dataset=any(item.is_synthetic for item in items) if items else True,
        )
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable while querying data assets.",
        ) from exc


@router.get("/{asset_identifier}", response_model=AssetDetailRead)
def get_asset_detail(
    asset_identifier: str,
    db: Session = Depends(get_db),
) -> AssetDetailRead:
    try:
        stmt = _load_asset_query()
        if asset_identifier.isdigit():
            stmt = stmt.where(DataAsset.id == int(asset_identifier))
        else:
            stmt = stmt.where(DataAsset.slug == asset_identifier)

        asset = db.scalars(stmt).first()
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable while retrieving asset details.",
        ) from exc

    if asset is None:
        raise HTTPException(
            status_code=404,
            detail=f"Data asset '{asset_identifier}' was not found.",
        )
    return _to_detail(asset)
