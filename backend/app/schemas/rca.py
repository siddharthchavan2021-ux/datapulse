from datetime import datetime

from pydantic import BaseModel


class RcaFactorScore(BaseModel):
    key: str
    label: str
    score: float
    max_score: float
    explanation: str


class RcaEvidenceObservation(BaseModel):
    id: int
    asset_slug: str
    asset_name: str
    signal_type: str
    status: str
    expected_value: float
    observed_value: float
    expected_unit: str
    deviation_pct: float | None
    explanation: str
    scenario_tag: str
    is_injected_issue: bool
    is_synthetic: bool
    run_key: str
    detected_at: datetime


class RcaCandidateRead(BaseModel):
    rank: int
    asset_id: int
    asset_slug: str
    asset_name: str
    schema_name: str
    domain: str
    asset_type: str
    owner: str
    source_system: str
    plausibility_score: float
    max_score: float
    confidence_label: str
    evidence_complete: bool
    first_detected_at: datetime | None
    failed_signal_count: int
    warning_signal_count: int
    failing_upstream_slugs: list[str]
    correlated_downstream_slugs: list[str]
    score_breakdown: list[RcaFactorScore]
    rationale: str
    uncertainty_note: str


class RcaHealthyUpstreamCheck(BaseModel):
    asset_id: int
    asset_slug: str
    asset_name: str
    relationship_type: str
    connected_to_slug: str
    monitor_count: int
    all_healthy: bool
    latest_observations: list[RcaEvidenceObservation]


class RcaImpactNode(BaseModel):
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
    impact_role: str
    hop_distance: int | None
    monitor_status: str
    active_signal_summary: str


class RcaImpactEdge(BaseModel):
    id: int
    source_id: int
    source_slug: str
    target_id: int
    target_slug: str
    relationship_type: str
    description: str
    is_on_impact_path: bool


class RcaDependencyPath(BaseModel):
    from_slug: str
    to_slug: str
    hop_count: int
    impact_classification: str
    node_slugs: list[str]
    relationship_types: list[str]
    summary: str


class RcaImpactSummary(BaseModel):
    origin_candidate_slug: str
    observed_issue_slugs: list[str]
    potentially_affected_slugs: list[str]
    checked_healthy_upstream_slugs: list[str]
    dependency_paths: list[RcaDependencyPath]
    impact_nodes: list[RcaImpactNode]
    impact_edges: list[RcaImpactEdge]


class RcaIncidentSummary(BaseModel):
    incident_id: str
    title: str
    status: str
    severity: str
    detected_at: datetime
    latest_signal_at: datetime
    affected_asset_count: int
    observed_signal_count: int
    potentially_affected_count: int
    top_candidate_slug: str
    top_candidate_name: str
    top_candidate_score: float
    confidence_label: str
    evidence_complete: bool
    is_synthetic_dataset: bool


class RcaIncidentListResponse(BaseModel):
    incidents: list[RcaIncidentSummary]
    total: int
    is_synthetic_dataset: bool
    methodology_note: str


class RcaIncidentDetailResponse(BaseModel):
    incident: RcaIncidentSummary
    disclaimer: str
    methodology_note: str
    candidates: list[RcaCandidateRead]
    checked_healthy_upstreams: list[RcaHealthyUpstreamCheck]
    evidence: list[RcaEvidenceObservation]
    impact: RcaImpactSummary
    is_synthetic_dataset: bool
