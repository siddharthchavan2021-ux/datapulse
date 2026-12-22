export type NavId =
  | 'overview'
  | 'scenarios'
  | 'discovery'
  | 'lineage'
  | 'observability'
  | 'rca'
  | 'trust'
  | 'governance'

export type NavGroup = 'workspace' | 'intelligence'

export interface NavItem {
  id: NavId
  label: string
  shortDescription: string
  group: NavGroup
  isLiveBacked?: boolean
  navTag?: string
}

export type HealthState = 'checking' | 'connected' | 'error'

export interface ServiceHealth {
  state: HealthState
  latencyMs: number | null
  lastChecked: string | null
  detail: string
  errorMessage: string | null
}

export interface SystemHealthSnapshot {
  api: ServiceHealth
  database: ServiceHealth
  isRefreshing: boolean
}

export interface ActivityEvent {
  id: string
  title: string
  detail: string
  timestamp: string
  tone: 'success' | 'error' | 'neutral'
}

export interface ModuleCapability {
  title: string
  description: string
}

export interface ModulePlaceholderSpec {
  id: Exclude<NavId, 'overview'>
  title: string
  eyebrow: string
  summary: string
  plannedEndpoint: string
  capabilities: ModuleCapability[]
  previewKind: 'table' | 'lineage' | 'matrix'
  tableColumns?: string[]
  lineageStages?: Array<{ label: string; title: string; detail: string }>
  matrixItems?: Array<{ title: string; description: string; status: string }>
}
