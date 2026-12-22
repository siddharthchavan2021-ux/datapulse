export type SimulationMode =
  | 'normal'
  | 'pipeline_failure'
  | 'business_decline'
  | 'source_unavailable'
  | 'recovered'
  | string

export type FailureScenario = 'pipeline_failure' | 'business_decline' | 'source_unavailable'

export interface SimulationStatus {
  mode: SimulationMode
  active_batch_id: string
  active_incident_code: string | null
  active_incident_status: string | null
  run_sequence: number
  incident_sequence: number
  summary_note: string
  updated_at: string | null
  is_synthetic_demo: boolean
}

export interface SimulationActionResponse {
  action: string
  already_active: boolean
  status: SimulationStatus
  incident_code?: string | null
  resolved_incidents?: string[]
  message: string
}

export interface DashboardSummary {
  metrics: {
    total_data_assets: number
    trusted_assets: number
    assets_requiring_attention: number
    low_trust_assets: number
    active_incidents: number
    failed_quality_checks: number
    warning_quality_checks: number
    healthy_quality_checks: number
    total_quality_checks: number
    pending_governance_reviews: number
    average_trust_score: number
  }
  trust_distribution: {
    trusted: number
    needs_attention: number
    low_trust: number
    total: number
  }
  monitoring_overview: {
    healthy: number
    warning: number
    failed: number
    total: number
  }
  simulation: SimulationStatus
  recent_incidents: Array<{
    incident_code: string
    title: string
    severity: string
    status: string
    is_active: boolean
    simulation_mode: string
    originating_asset_slug: string
    detected_at: string
    resolved_at: string | null
    affected_count: number
  }>
  critical_assets: Array<{
    slug: string
    name: string
    domain: string
    overall_score: number
    trust_status: string
    direct_monitoring_status: string
    has_upstream_advisory: boolean
  }>
  recent_decisions: Array<{
    id: number
    finding_id: number
    finding_title: string
    asset_slug: string
    asset_name: string
    decision: string
    reviewer_name: string
    decided_at: string
  }>
  reconciliation_overview: Array<{
    batch_id: string
    destination_slug: string
    destination_name: string
    status: string
    diagnosis_label: string
    reconciliation_rate_pct: number | null
    discrepancy_count: number | null
  }>
  refreshed_at: string
  is_synthetic_demo: boolean
}

export interface ReconciliationItem {
  id: number
  batch_id: string
  pipeline_run_id: string
  reporting_interval: string
  source_reporting_interval: string
  source_slug: string | null
  source_label: string
  destination_slug: string
  destination_name: string
  historical_baseline_count: number | null
  source_record_count: number | null
  expected_destination_count: number | null
  destination_record_count: number | null
  duplicate_record_count: number
  source_total_amount: number | null
  destination_total_amount: number | null
  amount_discrepancy: number | null
  transformation_rule: string
  discrepancy_count: number | null
  reconciliation_rate_pct: number | null
  status: string
  diagnosis_label: string
  explanation: string
  scenario_tag: string
  is_latest: boolean
  is_synthetic: boolean
  reconciled_at: string
}

export interface ReconciliationListResponse {
  items: ReconciliationItem[]
  total: number
  is_synthetic_dataset: boolean
}

export interface IncidentTimelineEventItem {
  id: number
  event_type: string
  title: string
  detail: string
  occurred_at: string
}

export interface IncidentOccurrenceItem {
  id: number
  incident_code: string
  incident_type: string
  title: string
  originating_asset_slug: string
  originating_asset_name: string
  severity: string
  status: string
  is_active: boolean
  simulation_mode: string
  batch_id: string
  affected_asset_slugs: string[]
  reconciliation_summary: {
    batch_id: string
    status: string
    diagnosis_label: string
    source_record_count: number | null
    destination_record_count: number | null
    discrepancy_count: number | null
    reconciliation_rate_pct: number | null
  } | null
  detected_at: string
  resolved_at: string | null
  is_synthetic: boolean
  linked_finding_count: number
  timeline?: IncidentTimelineEventItem[]
  linked_findings?: Array<{
    id: number
    finding_key: string
    title: string
    severity: string
    current_status: string
    decision_count: number
  }>
}

export interface EnrichedRcaAnalysis {
  incident_code: string
  title: string
  status: string
  severity: string
  simulation_mode: string
  batch_id: string
  detected_at: string
  resolved_at: string | null
  origin_slug: string
  origin_name: string
  likely_hypothesis: string
  plausibility_level: 'High' | 'Medium' | 'Low' | string
  supporting_evidence: string[]
  contradicting_evidence: string[]
  missing_evidence: string[]
  disclaimer: string
  reconciliation: {
    batch_id: string
    status: string
    diagnosis_label: string
    source_record_count: number | null
    expected_destination_count: number | null
    destination_record_count: number | null
    discrepancy_count: number | null
    reconciliation_rate_pct: number | null
    explanation: string
  } | null
  timeline: IncidentTimelineEventItem[]
}

export interface PurposePolicyItem {
  key: string
  label: string
  description: string
  min_health_for_recommended: number
  min_health_for_caution: number
  blocks_on_upstream_failed: boolean
  blocks_on_upstream_warning: boolean
  blocks_on_reconciliation_mismatch: boolean
  supports_verified_historical_snapshot: boolean
}

export interface PurposeTrustAssessment {
  asset_id: string
  asset_name: string
  health_score: number
  max_score: number
  trust_status: string
  purpose: string
  purpose_label: string
  reporting_period: string
  recommendation:
    | 'RECOMMENDED_FOR_USE'
    | 'USE_WITH_CAUTION'
    | 'HOLD_FOR_REVIEW'
    | 'INSUFFICIENT_EVIDENCE'
    | string
  reasons: string[]
  upstream_risks: string[]
  evidence: string[]
  recommended_actions: string[]
  limitations: string[]
  advisory_only: boolean
  is_synthetic_dataset: boolean
}

export interface IncidentLineageImpactNode {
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
  impact_class:
    | 'origin_failure'
    | 'confirmed_impact'
    | 'potential_impact'
    | 'warning_degraded'
    | 'healthy'
    | 'unknown'
    | string
  impact_reason: string
  latest_record_count: number | null
  last_updated_at: string | null
  trust_score: number | null
  trust_status: string | null
  monitor_status: string
  reconciliation_status: string | null
  quality_checks: Array<{
    signal_type: string
    status: string
    observed_value: number
    expected_value: number
    expected_unit: string
  }>
  related_incident_codes: string[]
}

export interface IncidentLineageImpactResponse {
  incident_code: string
  incident_status: string
  origin_slug: string
  nodes: IncidentLineageImpactNode[]
  edges: Array<{
    id: number
    source_id: number
    source_slug: string
    target_id: number
    target_slug: string
    relationship_type: string
    description: string
  }>
  impacted_edge_ids: number[]
  distinction_note: string
}
