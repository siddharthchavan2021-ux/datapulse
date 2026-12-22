from datetime import datetime

from pydantic import BaseModel


class TrustScoringRulesRead(BaseModel):
    freshness_max: float
    data_quality_max: float
    lineage_provenance_max: float
    governance_metadata_max: float
    total_max: float
    trusted_threshold: float
    needs_attention_threshold: float
    data_quality_scope_note: str
    governance_scope_note: str


class TrustDimensionRead(BaseModel):
    key: str
    label: str
    score: float
    max_score: float
    evidence_status: str
    explanation: str
    caveat: str | None = None


class TrustUpstreamAdvisory(BaseModel):
    asset_slug: str
    asset_name: str
    hop_distance: int
    relationship_path: str
    monitor_status: str
    affected_signals: list[str]
    advisory_note: str


class TrustEvidenceCheck(BaseModel):
    signal_type: str
    status: str
    expected_value: float
    observed_value: float
    expected_unit: str
    deviation_pct: float | None
    detected_at: datetime
    is_injected_issue: bool
    is_synthetic: bool


class TrustAssetAssessmentRead(BaseModel):
    id: int
    slug: str
    name: str
    schema_name: str
    domain: str
    asset_type: str
    owner: str
    source_system: str
    update_frequency: str
    overall_score: float
    max_score: float
    trust_status: str
    status_explanation: str
    direct_monitoring_status: str
    evidence_complete: bool
    missing_evidence_dimensions: list[str]
    observed_issue_dimensions: list[str]
    governance_approval_status: str
    governance_approval_label: str
    governance_approval_note: str
    data_quality_scope_note: str
    has_upstream_advisory: bool
    upstream_risk_advisories: list[TrustUpstreamAdvisory]
    dimensions: list[TrustDimensionRead]
    direct_checks: list[TrustEvidenceCheck]
    is_synthetic: bool


class TrustSummaryRead(BaseModel):
    total_assets: int
    average_score: float
    trusted_count: int
    needs_attention_count: int
    low_trust_count: int
    missing_evidence_count: int
    assets_with_advisories_count: int


class TrustListResponse(BaseModel):
    summary: TrustSummaryRead
    scoring_rules: TrustScoringRulesRead
    items: list[TrustAssetAssessmentRead]
    domains: list[str]
    statuses: list[str]
    is_synthetic_dataset: bool


class TrustDetailResponse(BaseModel):
    assessment: TrustAssetAssessmentRead
    scoring_rules: TrustScoringRulesRead
    is_synthetic_dataset: bool
