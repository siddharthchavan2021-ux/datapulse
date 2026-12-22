export type TrustStatus = 'Trusted' | 'Needs Attention' | 'Low Trust' | string
export type EvidenceStatus =
  | 'observed_healthy'
  | 'observed_warning'
  | 'observed_issue'
  | 'missing_evidence'
  | string

export interface TrustScoringRules {
  freshness_max: number
  data_quality_max: number
  lineage_provenance_max: number
  governance_metadata_max: number
  total_max: number
  trusted_threshold: number
  needs_attention_threshold: number
  data_quality_scope_note: string
  governance_scope_note: string
}

export interface TrustDimension {
  key: string
  label: string
  score: number
  max_score: number
  evidence_status: EvidenceStatus
  explanation: string
  caveat: string | null
}

export interface TrustUpstreamAdvisory {
  asset_slug: string
  asset_name: string
  hop_distance: number
  relationship_path: string
  monitor_status: string
  affected_signals: string[]
  advisory_note: string
}

export interface TrustEvidenceCheck {
  signal_type: string
  status: string
  expected_value: number
  observed_value: number
  expected_unit: string
  deviation_pct: number | null
  detected_at: string
  is_injected_issue: boolean
  is_synthetic: boolean
}

export interface TrustAssetAssessment {
  id: number
  slug: string
  name: string
  schema_name: string
  domain: string
  asset_type: string
  owner: string
  source_system: string
  update_frequency: string
  overall_score: number
  max_score: number
  trust_status: TrustStatus
  status_explanation: string
  direct_monitoring_status: string
  evidence_complete: boolean
  missing_evidence_dimensions: string[]
  observed_issue_dimensions: string[]
  governance_approval_status: string
  governance_approval_label: string
  governance_approval_note: string
  data_quality_scope_note: string
  has_upstream_advisory: boolean
  upstream_risk_advisories: TrustUpstreamAdvisory[]
  dimensions: TrustDimension[]
  direct_checks: TrustEvidenceCheck[]
  is_synthetic: boolean
}

export interface TrustSummary {
  total_assets: number
  average_score: number
  trusted_count: number
  needs_attention_count: number
  low_trust_count: number
  missing_evidence_count: number
  assets_with_advisories_count: number
}

export interface TrustListResponse {
  summary: TrustSummary
  scoring_rules: TrustScoringRules
  items: TrustAssetAssessment[]
  domains: string[]
  statuses: string[]
  is_synthetic_dataset: boolean
}

export interface TrustDetailResponse {
  assessment: TrustAssetAssessment
  scoring_rules: TrustScoringRules
  is_synthetic_dataset: boolean
}

export interface TrustQueryParams {
  search?: string
  status?: string
  domain?: string
}
