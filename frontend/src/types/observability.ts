export type MonitorStatus = 'healthy' | 'warning' | 'failed'
export type MonitorSignalType = 'freshness' | 'volume'

export interface CorrelatedUpstreamIssue {
  asset_id: number
  asset_slug: string
  asset_name: string
  relationship_type: string
  signal_type: string
  status: MonitorStatus
  note: string
}

export interface MonitoringCheck {
  id: number
  config_id: number
  asset_id: number
  asset_slug: string
  asset_name: string
  schema_name: string
  domain: string
  asset_type: string
  update_frequency: string
  run_key: string
  signal_type: MonitorSignalType | string
  status: MonitorStatus
  expected_value: number
  observed_value: number
  expected_unit: string
  warning_threshold: number
  failure_threshold: number
  deviation_pct: number | null
  explanation: string
  scenario_tag: string
  is_injected_issue: boolean
  is_synthetic: boolean
  detected_at: string
  correlated_upstream_issues: CorrelatedUpstreamIssue[]
}

export interface ObservabilitySummary {
  total_monitors: number
  healthy_count: number
  warning_count: number
  failed_count: number
  injected_issue_count: number
}

export interface ObservabilityFacetAsset {
  slug: string
  name: string
}

export interface ObservabilityListResponse {
  items: MonitoringCheck[]
  summary: ObservabilitySummary
  assets: ObservabilityFacetAsset[]
  signal_types: string[]
  statuses: string[]
  is_synthetic_dataset: boolean
}

export interface ObservabilityHistoryResponse {
  items: MonitoringCheck[]
  total: number
  order: 'asc' | 'desc'
  is_synthetic_dataset: boolean
}

export interface ObservabilityQueryParams {
  asset?: string
  signal_type?: string
  status?: string
}
