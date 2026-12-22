from pydantic import BaseModel


class LineageNodeRead(BaseModel):
    id: int
    slug: str
    name: str
    schema_name: str
    asset_type: str
    domain: str
    owner: str
    source_system: str
    update_frequency: str
    is_synthetic: bool
    stage: str
    upstream_count: int
    downstream_count: int
    upstream_slugs: list[str]
    downstream_slugs: list[str]


class LineageEdgeRead(BaseModel):
    id: int
    source_id: int
    source_slug: str
    target_id: int
    target_slug: str
    relationship_type: str
    description: str


class LineageGraphResponse(BaseModel):
    nodes: list[LineageNodeRead]
    edges: list[LineageEdgeRead]
    total_nodes: int
    total_edges: int
    asset_types: list[str]
    is_synthetic_dataset: bool


class AssetLineageDetailResponse(BaseModel):
    node: LineageNodeRead
    upstream_nodes: list[LineageNodeRead]
    downstream_nodes: list[LineageNodeRead]
    edges: list[LineageEdgeRead]
    total_upstream: int
    total_downstream: int
    is_synthetic_dataset: bool
