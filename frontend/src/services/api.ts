import type { AssetDetail, AssetListResponse, AssetQueryParams } from '../types/assets'
import type { AssetLineageDetailResponse, LineageGraphResponse } from '../types/lineage'
import type {
  ObservabilityHistoryResponse,
  ObservabilityListResponse,
  ObservabilityQueryParams,
} from '../types/observability'
import type {
  DashboardSummary,
  EnrichedRcaAnalysis,
  FailureScenario,
  IncidentLineageImpactResponse,
  IncidentOccurrenceItem,
  PurposePolicyItem,
  PurposeTrustAssessment,
  ReconciliationListResponse,
  SimulationActionResponse,
  SimulationStatus,
} from '../types/operations'
import type { RcaIncidentDetailResponse, RcaIncidentListResponse } from '../types/rca'
import type {
  GovernanceDecisionSubmitPayload,
  GovernanceFindingDetail,
  GovernanceFindingListResponse,
  GovernanceHistoryResponse,
  GovernanceQueryParams,
} from '../types/governance'
import type { TrustDetailResponse, TrustListResponse, TrustQueryParams } from '../types/trust'

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000/api/v1'

export interface ApiHealthResponse {
  status: string
  service: string
}

export interface DatabaseHealthResponse {
  status: string
  database: string
}

export async function checkApiHealth(): Promise<ApiHealthResponse> {
  const response = await fetch(`${API_BASE_URL}/health`)
  if (!response.ok) throw new Error(`API returned ${response.status}`)
  return response.json()
}

export async function checkDatabaseHealth(): Promise<DatabaseHealthResponse> {
  const response = await fetch(`${API_BASE_URL}/health/db`)
  if (!response.ok) throw new Error(`Database health returned ${response.status}`)
  return response.json()
}

export async function listAssets(params: AssetQueryParams = {}): Promise<AssetListResponse> {
  const query = new URLSearchParams()
  if (params.search?.trim()) query.set('search', params.search.trim())
  if (params.domain) query.set('domain', params.domain)
  if (params.asset_type) query.set('asset_type', params.asset_type)

  const suffix = query.toString() ? `?${query.toString()}` : ''
  const response = await fetch(`${API_BASE_URL}/assets${suffix}`)
  if (!response.ok) {
    throw new Error(`Assets API returned ${response.status}`)
  }
  return response.json()
}

export async function getAssetDetail(identifier: string | number): Promise<AssetDetail> {
  const response = await fetch(`${API_BASE_URL}/assets/${encodeURIComponent(String(identifier))}`)
  if (!response.ok) {
    throw new Error(`Asset detail API returned ${response.status}`)
  }
  return response.json()
}

export async function getLineageGraph(): Promise<LineageGraphResponse> {
  const response = await fetch(`${API_BASE_URL}/lineage`)
  if (!response.ok) {
    throw new Error(`Lineage API returned ${response.status}`)
  }
  return response.json()
}

export async function getAssetLineage(
  identifier: string | number,
): Promise<AssetLineageDetailResponse> {
  const response = await fetch(`${API_BASE_URL}/lineage/${encodeURIComponent(String(identifier))}`)
  if (!response.ok) {
    throw new Error(`Asset lineage API returned ${response.status}`)
  }
  return response.json()
}

export async function getObservabilityChecks(
  params: ObservabilityQueryParams = {},
): Promise<ObservabilityListResponse> {
  const query = new URLSearchParams()
  if (params.asset) query.set('asset', params.asset)
  if (params.signal_type) query.set('signal_type', params.signal_type)
  if (params.status) query.set('status', params.status)
  const suffix = query.toString() ? `?${query.toString()}` : ''
  const response = await fetch(`${API_BASE_URL}/observability${suffix}`)
  if (!response.ok) {
    throw new Error(`Observability API returned ${response.status}`)
  }
  return response.json()
}

export async function getObservabilityHistory(
  params: ObservabilityQueryParams & { order?: 'asc' | 'desc'; limit?: number } = {},
): Promise<ObservabilityHistoryResponse> {
  const query = new URLSearchParams()
  if (params.asset) query.set('asset', params.asset)
  if (params.signal_type) query.set('signal_type', params.signal_type)
  if (params.status) query.set('status', params.status)
  if (params.order) query.set('order', params.order)
  if (params.limit) query.set('limit', String(params.limit))
  const suffix = query.toString() ? `?${query.toString()}` : ''
  const response = await fetch(`${API_BASE_URL}/observability/history${suffix}`)
  if (!response.ok) {
    throw new Error(`Observability history API returned ${response.status}`)
  }
  return response.json()
}

export async function getRcaIncidents(): Promise<RcaIncidentListResponse> {
  const response = await fetch(`${API_BASE_URL}/rca/incidents`)
  if (!response.ok) {
    throw new Error(`RCA incidents API returned ${response.status}`)
  }
  return response.json()
}

export async function getRcaIncidentDetail(
  incidentId: string,
): Promise<RcaIncidentDetailResponse> {
  const response = await fetch(
    `${API_BASE_URL}/rca/incidents/${encodeURIComponent(incidentId)}`,
  )
  if (!response.ok) {
    throw new Error(`RCA incident detail API returned ${response.status}`)
  }
  return response.json()
}

export async function getTrustAssessments(
  params: TrustQueryParams = {},
): Promise<TrustListResponse> {
  const query = new URLSearchParams()
  if (params.search?.trim()) query.set('search', params.search.trim())
  if (params.status) query.set('status', params.status)
  if (params.domain) query.set('domain', params.domain)
  const suffix = query.toString() ? `?${query.toString()}` : ''
  const response = await fetch(`${API_BASE_URL}/trust${suffix}`)
  if (!response.ok) {
    throw new Error(`Trust Center API returned ${response.status}`)
  }
  return response.json()
}

export async function getAssetTrustDetail(
  identifier: string | number,
): Promise<TrustDetailResponse> {
  const response = await fetch(
    `${API_BASE_URL}/trust/${encodeURIComponent(String(identifier))}`,
  )
  if (!response.ok) {
    throw new Error(`Trust detail API returned ${response.status}`)
  }
  return response.json()
}

export async function getGovernanceFindings(
  params: GovernanceQueryParams = {},
): Promise<GovernanceFindingListResponse> {
  const query = new URLSearchParams()
  if (params.status) query.set('status', params.status)
  if (params.severity) query.set('severity', params.severity)
  if (params.asset) query.set('asset', params.asset)
  if (params.review_state) query.set('review_state', params.review_state)
  const suffix = query.toString() ? `?${query.toString()}` : ''
  const response = await fetch(`${API_BASE_URL}/governance/findings${suffix}`)
  if (!response.ok) {
    throw new Error(`Governance API returned ${response.status}`)
  }
  return response.json()
}

export async function getGovernanceFindingDetail(
  findingId: number,
): Promise<GovernanceFindingDetail> {
  const response = await fetch(`${API_BASE_URL}/governance/findings/${findingId}`)
  if (!response.ok) {
    throw new Error(`Governance finding API returned ${response.status}`)
  }
  return response.json()
}

export async function submitGovernanceDecision(
  findingId: number,
  payload: GovernanceDecisionSubmitPayload,
): Promise<GovernanceFindingDetail> {
  const response = await fetch(`${API_BASE_URL}/governance/findings/${findingId}/decisions`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!response.ok) {
    let message = `Decision submission returned ${response.status}`
    try {
      const errBody = (await response.json()) as { detail?: unknown }
      if (typeof errBody.detail === 'string') {
        message = errBody.detail
      } else if (Array.isArray(errBody.detail) && errBody.detail.length > 0) {
        const first = errBody.detail[0] as { msg?: string }
        if (first.msg) message = first.msg
      }
    } catch {
      // Keep default HTTP status message
    }
    throw new Error(message)
  }
  return response.json()
}

export async function getGovernanceHistory(limit = 100): Promise<GovernanceHistoryResponse> {
  const response = await fetch(`${API_BASE_URL}/governance/history?limit=${limit}`)
  if (!response.ok) {
    throw new Error(`Governance history API returned ${response.status}`)
  }
  return response.json()
}

export async function getDashboardSummary(): Promise<DashboardSummary> {
  const response = await fetch(`${API_BASE_URL}/dashboard/summary`)
  if (!response.ok) {
    throw new Error(`Dashboard summary API returned ${response.status}`)
  }
  return response.json()
}

export async function getSimulationStatus(): Promise<SimulationStatus> {
  const response = await fetch(`${API_BASE_URL}/simulation/status`)
  if (!response.ok) throw new Error(`Simulation status API returned ${response.status}`)
  return response.json()
}

export async function runNormalSimulation(): Promise<SimulationActionResponse> {
  const response = await fetch(`${API_BASE_URL}/simulation/normal`, { method: 'POST' })
  if (!response.ok) throw new Error(`Normal simulation failed (${response.status})`)
  return response.json()
}

export async function runFailureSimulation(
  scenario: FailureScenario = 'pipeline_failure',
): Promise<SimulationActionResponse> {
  const response = await fetch(`${API_BASE_URL}/simulation/failure`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ scenario }),
  })
  if (!response.ok) throw new Error(`Failure simulation failed (${response.status})`)
  return response.json()
}

export async function runRecoverSimulation(): Promise<SimulationActionResponse> {
  const response = await fetch(`${API_BASE_URL}/simulation/recover`, { method: 'POST' })
  if (!response.ok) throw new Error(`Recovery failed (${response.status})`)
  return response.json()
}

export async function runResetSimulation(confirm: boolean): Promise<SimulationActionResponse> {
  const response = await fetch(`${API_BASE_URL}/simulation/reset`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ confirm }),
  })
  if (!response.ok) throw new Error(`Demo reset failed (${response.status})`)
  return response.json()
}

export async function listReconciliationRecords(
  latestOnly = false,
): Promise<ReconciliationListResponse> {
  const suffix = latestOnly ? '?latest_only=true' : ''
  const response = await fetch(`${API_BASE_URL}/reconciliation${suffix}`)
  if (!response.ok) throw new Error(`Reconciliation API returned ${response.status}`)
  return response.json()
}

export async function listIncidentOccurrences(): Promise<{
  items: IncidentOccurrenceItem[]
  total: number
  active_count: number
}> {
  const response = await fetch(`${API_BASE_URL}/incidents`)
  if (!response.ok) throw new Error(`Incidents API returned ${response.status}`)
  return response.json()
}

export async function getEnrichedRcaAnalysis(
  incidentCode: string,
): Promise<EnrichedRcaAnalysis> {
  const response = await fetch(
    `${API_BASE_URL}/rca/analysis/${encodeURIComponent(incidentCode)}`,
  )
  if (!response.ok) throw new Error(`Enriched RCA API returned ${response.status}`)
  return response.json()
}

export async function getIncidentLineageImpact(
  incidentCode: string,
): Promise<IncidentLineageImpactResponse> {
  const response = await fetch(
    `${API_BASE_URL}/lineage/impact/${encodeURIComponent(incidentCode)}`,
  )
  if (!response.ok) throw new Error(`Lineage impact API returned ${response.status}`)
  return response.json()
}

export async function getTrustPurposes(): Promise<{ purposes: PurposePolicyItem[] }> {
  const response = await fetch(`${API_BASE_URL}/trust/purposes`)
  if (!response.ok) throw new Error(`Trust purposes API returned ${response.status}`)
  return response.json()
}

export async function getPurposeTrustAssessment(
  assetSlug: string,
  purpose: string,
  reportingPeriod = 'latest',
  verifiedHistoricalSnapshot?: boolean,
): Promise<PurposeTrustAssessment> {
  const query = new URLSearchParams({ purpose, reporting_period: reportingPeriod })
  if (verifiedHistoricalSnapshot !== undefined) {
    query.set('verified_historical_snapshot', String(verifiedHistoricalSnapshot))
  }
  const response = await fetch(
    `${API_BASE_URL}/trust/${encodeURIComponent(assetSlug)}/assessment?${query.toString()}`,
  )
  if (!response.ok) throw new Error(`Purpose trust API returned ${response.status}`)
  return response.json()
}

export interface DatasetScenario {
  id: string
  name: string
  severity: 'healthy' | 'warning' | 'critical' | string
  description: string
  primary_table: string
  tables: string[]
  expected_rows: number
  actual_rows: number
  issues: string[]
  is_active?: boolean
}

export interface DatasetScenarioPreview {
  scenario: DatasetScenario
  table: string
  columns: string[]
  rows: Record<string, string>[]
  total_rows: number
  execution_log: {
    pipeline_id: string
    batch_id: string
    status: string
    started_at: string
    ended_at: string
    expected_count: number
    received_count: number
    error_code: string
    message: string
  } | null
  is_active: boolean
}

export async function listDatasetScenarios(): Promise<{
  active_scenario_id: string
  items: DatasetScenario[]
  total: number
}> {
  const response = await fetch(`${API_BASE_URL}/datasets/scenarios`)
  if (!response.ok) throw new Error(`Dataset scenarios API returned ${response.status}`)
  return response.json()
}

export async function previewDatasetScenario(
  scenarioId: string,
  table?: string,
  limit = 15,
): Promise<DatasetScenarioPreview> {
  const query = new URLSearchParams({ limit: String(limit) })
  if (table) query.set('table', table)
  const response = await fetch(
    `${API_BASE_URL}/datasets/scenarios/${encodeURIComponent(scenarioId)}/preview?${query.toString()}`,
  )
  if (!response.ok) throw new Error(`Dataset preview API returned ${response.status}`)
  return response.json()
}

export async function activateDatasetScenario(scenarioId: string): Promise<{
  active_scenario_id: string
  scenario: DatasetScenario
  message: string
}> {
  const response = await fetch(
    `${API_BASE_URL}/datasets/scenarios/${encodeURIComponent(scenarioId)}/activate`,
    { method: 'POST' },
  )
  if (!response.ok) throw new Error(`Activate scenario failed (${response.status})`)
  return response.json()
}
