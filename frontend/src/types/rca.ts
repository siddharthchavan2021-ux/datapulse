export interface RcaFactorScore {
  key: string
  label: string
  score: number
  max_score: number
  explanation: string
}

export interface RcaEvidenceObservation {
  id: number
  asset_slug: string
  asset_name: string
  signal_type: string
  status: string
  expected_value: number
  observed_value: number
  expected_unit: string
  deviation_pct: number | null
  explanation: string
  scenario_tag: string
  is_injected_issue: boolean
  is_synthetic: boolean
  run_key: string
  detected_at: string
}

export interface RcaCandidate {
  rank: number
  asset_id: number
  asset_slug: string
  asset_name: string
  schema_name: string
  domain: string
  asset_type: string
  owner: string
  source_system: string
  plausibility_score: number
  max_score: number
  confidence_label: string
  evidence_complete: boolean
  first_detected_at: string | null
  failed_signal_count: number
  warning_signal_count: number
  failing_upstream_slugs: string[]
  correlated_downstream_slugs: string[]
  score_breakdown: RcaFactorScore[]
  rationale: string
  uncertainty_note: string
}

export interface RcaHealthyUpstreamCheck {
  asset_id: number
  asset_slug: string
  asset_name: string
  relationship_type: string
  connected_to_slug: string
  monitor_count: number
  all_healthy: boolean
  latest_observations: RcaEvidenceObservation[]
}

export type RcaImpactRole =
  | 'origin_candidate'
  | 'observed_issue'
  | 'potentially_affected'
  | 'checked_healthy_upstream'

export interface RcaImpactNode {
  id: number
  slug: string
  name: string
  schema_name: string
  asset_type: string
  domain: string
  owner: string
  source_system: string
  update_frequency: string
  is_synthetic: boolean
  stage: 'source' | 'transformation' | 'consumer' | 'standalone'
  upstream_count: number
  downstream_count: number
  upstream_slugs: string[]
  downstream_slugs: string[]
  impact_role: RcaImpactRole
  hop_distance: number | null
  monitor_status: string
  active_signal_summary: string
}

export interface RcaImpactEdge {
  id: number
  source_id: number
  source_slug: string
  target_id: number
  target_slug: string
  relationship_type: string
  description: string
  is_on_impact_path: boolean
}

export interface RcaDependencyPath {
  from_slug: string
  to_slug: string
  hop_count: number
  impact_classification: 'observed_issue' | 'potentially_affected' | string
  node_slugs: string[]
  relationship_types: string[]
  summary: string
}

export interface RcaImpactSummary {
  origin_candidate_slug: string
  observed_issue_slugs: string[]
  potentially_affected_slugs: string[]
  checked_healthy_upstream_slugs: string[]
  dependency_paths: RcaDependencyPath[]
  impact_nodes: RcaImpactNode[]
  impact_edges: RcaImpactEdge[]
}

export interface RcaIncidentSummary {
  incident_id: string
  title: string
  status: string
  severity: string
  detected_at: string
  latest_signal_at: string
  affected_asset_count: number
  observed_signal_count: number
  potentially_affected_count: number
  top_candidate_slug: string
  top_candidate_name: string
  top_candidate_score: number
  confidence_label: string
  evidence_complete: boolean
  is_synthetic_dataset: boolean
}

export interface RcaIncidentListResponse {
  incidents: RcaIncidentSummary[]
  total: number
  is_synthetic_dataset: boolean
  methodology_note: string
}

export interface RcaIncidentDetailResponse {
  incident: RcaIncidentSummary
  disclaimer: string
  methodology_note: string
  candidates: RcaCandidate[]
  checked_healthy_upstreams: RcaHealthyUpstreamCheck[]
  evidence: RcaEvidenceObservation[]
  impact: RcaImpactSummary
  is_synthetic_dataset: boolean
}
