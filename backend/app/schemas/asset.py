from datetime import datetime

from pydantic import BaseModel, ConfigDict


class AssetColumnRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ordinal_position: int
    name: str
    data_type: str
    is_nullable: bool
    is_primary_key: bool
    description: str


class AssetLineageRef(BaseModel):
    id: int
    slug: str
    name: str
    schema_name: str
    asset_type: str
    domain: str
    relationship_type: str
    description: str


class AssetSummaryRead(BaseModel):
    id: int
    slug: str
    name: str
    schema_name: str
    asset_type: str
    domain: str
    business_description: str
    owner: str
    source_system: str
    update_frequency: str
    tags: list[str]
    is_synthetic: bool
    column_count: int
    upstream_count: int
    downstream_count: int
    updated_at: datetime


class AssetDetailRead(BaseModel):
    id: int
    slug: str
    name: str
    schema_name: str
    asset_type: str
    domain: str
    technical_description: str
    business_description: str
    owner: str
    source_system: str
    update_frequency: str
    tags: list[str]
    is_synthetic: bool
    columns: list[AssetColumnRead]
    upstream: list[AssetLineageRef]
    downstream: list[AssetLineageRef]
    created_at: datetime
    updated_at: datetime


class AssetListResponse(BaseModel):
    items: list[AssetSummaryRead]
    total: int
    domains: list[str]
    asset_types: list[str]
    is_synthetic_dataset: bool
