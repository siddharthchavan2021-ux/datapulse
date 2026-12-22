from datetime import datetime

from pydantic import BaseModel


class CorrelatedUpstreamIssue(BaseModel):
    asset_id: int
    asset_slug: str
    asset_name: str
    relationship_type: str
    signal_type: str
    status: str
    note: str


class MonitorConfigRead(BaseModel):
    id: int
    asset_id: int
    asset_slug: str
    signal_type: str
    expected_value: float
    expected_unit: str
    warning_threshold: float
    failure_threshold: float
    description: str
    is_synthetic: bool


class MonitoringCheckRead(BaseModel):
    id: int
    config_id: int
    asset_id: int
    asset_slug: str
    asset_name: str
    schema_name: str
    domain: str
    asset_type: str
    update_frequency: str
    run_key: str
    signal_type: str
    status: str
    expected_value: float
    observed_value: float
    expected_unit: str
    warning_threshold: float
    failure_threshold: float
    deviation_pct: float | None
    explanation: str
    scenario_tag: str
    is_injected_issue: bool
    is_synthetic: bool
    detected_at: datetime
    correlated_upstream_issues: list[CorrelatedUpstreamIssue] = []


class ObservabilitySummary(BaseModel):
    total_monitors: int
    healthy_count: int
    warning_count: int
    failed_count: int
    injected_issue_count: int


class ObservabilityFacetAsset(BaseModel):
    slug: str
    name: str


class ObservabilityListResponse(BaseModel):
    items: list[MonitoringCheckRead]
    summary: ObservabilitySummary
    assets: list[ObservabilityFacetAsset]
    signal_types: list[str]
    statuses: list[str]
    is_synthetic_dataset: bool


class ObservabilityHistoryResponse(BaseModel):
    items: list[MonitoringCheckRead]
    total: int
    order: str
    is_synthetic_dataset: bool


class AssetObservabilityDetailResponse(BaseModel):
    asset_id: int
    asset_slug: str
    asset_name: str
    schema_name: str
    update_frequency: str
    configs: list[MonitorConfigRead]
    latest_checks: list[MonitoringCheckRead]
    history: list[MonitoringCheckRead]
    is_synthetic_dataset: bool
