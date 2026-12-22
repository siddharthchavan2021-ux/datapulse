export type GovernanceDecisionValue = 'approved' | 'rejected' | 'needs_review'
export type GovernanceStatus = 'pending' | GovernanceDecisionValue | string
export type GovernanceSeverity = 'critical' | 'warning' | 'info' | string

export interface GovernanceDecision {
  id: number
  finding_id: number
  decision: GovernanceDecisionValue | string
  reviewer_name: string
  reviewer_note: string
  decided_at: string
  is_human_decision: boolean
}

export interface GovernanceAuditItem {
  id: number
  finding_id: number
  finding_title: string
  asset_slug: string
  asset_name: string
  decision: GovernanceDecisionValue | string
  reviewer_name: string
  reviewer_note: string
  decided_at: string
  is_human_decision: boolean
}

export interface GovernanceFindingSummary {
  id: number
  finding_key: string
  asset_id: number
  asset_slug: string
  asset_name: string
  schema_name: string
  domain: string
  category: string
  severity: GovernanceSeverity
  title: string
  explanation: string
  suggested_action: string
  source_modules: string[]
  current_status: GovernanceStatus
  is_automated_suggestion: boolean
  is_synthetic: boolean
  decision_count: number
  latest_decision: GovernanceDecision | null
  created_at: string
  updated_at: string
}

export interface GovernanceFindingDetail extends GovernanceFindingSummary {
  evidence_snapshot: Record<string, unknown>
  decisions: GovernanceDecision[]
}

export interface GovernanceSummaryCounts {
  total_findings: number
  pending_count: number
  completed_count: number
  approved_count: number
  rejected_count: number
  needs_review_count: number
}

export interface GovernanceFacetAsset {
  slug: string
  name: string
}

export interface GovernanceFindingListResponse {
  items: GovernanceFindingSummary[]
  summary: GovernanceSummaryCounts
  assets: GovernanceFacetAsset[]
  severities: string[]
  statuses: string[]
  auth_note: string
  is_synthetic_dataset: boolean
}

export interface GovernanceHistoryResponse {
  items: GovernanceAuditItem[]
  total: number
  auth_note: string
  is_synthetic_dataset: boolean
}

export interface GovernanceQueryParams {
  status?: string
  severity?: string
  asset?: string
  review_state?: 'pending' | 'completed'
}

export interface GovernanceDecisionSubmitPayload {
  decision: GovernanceDecisionValue
  reviewer_name: string
  reviewer_note: string
}
