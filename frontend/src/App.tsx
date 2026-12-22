import { useCallback, useEffect, useRef, useState } from 'react'
import { Sidebar } from './components/Sidebar'
import { SimulationBar } from './components/SimulationBar'
import { Topbar } from './components/Topbar'
import { MODULE_PLACEHOLDERS, NAV_ITEMS } from './data/navigation'
import { DataDiscoveryPage } from './pages/DataDiscoveryPage'
import { DataLineagePage } from './pages/DataLineagePage'
import { GovernancePage } from './pages/GovernancePage'
import { ModulePlaceholderPage } from './pages/ModulePlaceholderPage'
import { ObservabilityPage } from './pages/ObservabilityPage'
import { OverviewPage } from './pages/OverviewPage'
import { RootCauseAnalysisPage } from './pages/RootCauseAnalysisPage'
import { ScenariosPage } from './pages/ScenariosPage'
import { TrustCenterPage } from './pages/TrustCenterPage'
import { checkApiHealth, checkDatabaseHealth, getSimulationStatus } from './services/api'
import type { ActivityEvent, NavId, ServiceHealth, SystemHealthSnapshot } from './types/dashboard'
import type { SimulationStatus } from './types/operations'

const INITIAL_SERVICE_HEALTH: ServiceHealth = {
  state: 'checking',
  latencyMs: null,
  lastChecked: null,
  detail: 'Pending check',
  errorMessage: null,
}

function formatNow(): string {
  return new Date().toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  })
}

export default function App() {
  const [activeNav, setActiveNav] = useState<NavId>('overview')
  const [discoveryTargetSlug, setDiscoveryTargetSlug] = useState<string | null>(null)
  const [trustTargetSlug, setTrustTargetSlug] = useState<string | null>(null)
  const [trustStatusFilter, setTrustStatusFilter] = useState<string | null>(null)
  const [obsStatusFilter, setObsStatusFilter] = useState<string | null>(null)
  const [govReviewTab, setGovReviewTab] = useState<'all' | 'pending' | 'completed' | null>(null)
  const [selectedIncidentCode, setSelectedIncidentCode] = useState<string | null>(null)

  const [dataVersion, setDataVersion] = useState(0)
  const [simulationStatus, setSimulationStatus] = useState<SimulationStatus | null>(null)
  const [isSidebarOpen, setIsSidebarOpen] = useState(false)
  const [activities, setActivities] = useState<ActivityEvent[]>([])
  const [health, setHealth] = useState<SystemHealthSnapshot>({
    api: INITIAL_SERVICE_HEALTH,
    database: INITIAL_SERVICE_HEALTH,
    isRefreshing: false,
  })
  const checkCounter = useRef(0)

  const recordActivity = useCallback((entry: Omit<ActivityEvent, 'id' | 'timestamp'>) => {
    const timestamp = formatNow()
    setActivities((prev) => [
      {
        ...entry,
        id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
        timestamp,
      },
      ...prev.slice(0, 7),
    ])
  }, [])

  const refreshSimulationStatus = useCallback(async () => {
    try {
      const sim = await getSimulationStatus()
      setSimulationStatus(sim)
    } catch {
      // Simulation bar displays offline gracefully on action errors
    }
  }, [])

  const refreshHealth = useCallback(async () => {
    const runId = ++checkCounter.current
    setHealth((prev) => ({
      api: { ...prev.api, state: 'checking', errorMessage: null },
      database: { ...prev.database, state: 'checking', errorMessage: null },
      isRefreshing: true,
    }))

    const apiStart = performance.now()
    const apiPromise = checkApiHealth()
      .then((result): ServiceHealth => ({
        state: 'connected',
        latencyMs: Math.round(performance.now() - apiStart),
        lastChecked: formatNow(),
        detail: result.service || result.status,
        errorMessage: null,
      }))
      .catch((error: unknown): ServiceHealth => ({
        state: 'error',
        latencyMs: Math.round(performance.now() - apiStart),
        lastChecked: formatNow(),
        detail: 'No response',
        errorMessage:
          error instanceof Error ? error.message : 'Unable to reach FastAPI health endpoint.',
      }))

    const dbStart = performance.now()
    const dbPromise = checkDatabaseHealth()
      .then((result): ServiceHealth => {
        const connected = result.database === 'connected'
        return {
          state: connected ? 'connected' : 'error',
          latencyMs: Math.round(performance.now() - dbStart),
          lastChecked: formatNow(),
          detail: result.database || result.status,
          errorMessage: connected
            ? null
            : 'FastAPI responded, but PostgreSQL reported an unavailable connection.',
        }
      })
      .catch((error: unknown): ServiceHealth => ({
        state: 'error',
        latencyMs: Math.round(performance.now() - dbStart),
        lastChecked: formatNow(),
        detail: 'Check failed',
        errorMessage:
          error instanceof Error ? error.message : 'Unable to verify PostgreSQL health.',
      }))

    const [apiResult, dbResult] = await Promise.all([apiPromise, dbPromise])

    if (checkCounter.current !== runId) return

    setHealth({
      api: apiResult,
      database: dbResult,
      isRefreshing: false,
    })

    recordActivity({
      title:
        apiResult.state === 'connected'
          ? 'FastAPI health check passed'
          : 'FastAPI health check failed',
      detail:
        apiResult.state === 'connected'
          ? `Service "${apiResult.detail}" responded in ${apiResult.latencyMs} ms`
          : apiResult.errorMessage ?? 'Backend endpoint unreachable',
      tone: apiResult.state === 'connected' ? 'success' : 'error',
    })

    recordActivity({
      title:
        dbResult.state === 'connected'
          ? 'PostgreSQL 16 connection verified'
          : 'PostgreSQL 16 connection unavailable',
      detail:
        dbResult.state === 'connected'
          ? `SELECT 1 ping succeeded in ${dbResult.latencyMs} ms`
          : dbResult.errorMessage ?? 'Database ping failed',
      tone: dbResult.state === 'connected' ? 'success' : 'error',
    })
  }, [recordActivity])

  useEffect(() => {
    void refreshHealth()
    void refreshSimulationStatus()
  }, [refreshHealth, refreshSimulationStatus])

  useEffect(() => {
    function handleEscape(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        setIsSidebarOpen(false)
      }
    }
    document.addEventListener('keydown', handleEscape)
    return () => document.removeEventListener('keydown', handleEscape)
  }, [])

  const handleSimulationChanged = useCallback(
    (message: string) => {
      setDataVersion((v) => v + 1)
      void refreshSimulationStatus()
      recordActivity({
        title: 'Simulation state updated',
        detail: message,
        tone: 'neutral',
      })
    },
    [refreshSimulationStatus, recordActivity],
  )

  const handleOpenInDiscovery = useCallback((slug: string) => {
    setDiscoveryTargetSlug(slug)
    setActiveNav('discovery')
  }, [])

  const handleOpenLineage = useCallback((incidentCode?: string) => {
    if (incidentCode) setSelectedIncidentCode(incidentCode)
    setActiveNav('lineage')
  }, [])

  const handleOpenIncident = useCallback((incidentCode: string) => {
    setSelectedIncidentCode(incidentCode)
    setActiveNav('rca')
  }, [])

  const handleNavigateWithFilter = useCallback(
    (target: {
      nav: NavId
      assetSlug?: string
      incidentCode?: string
      obsStatus?: string
      trustStatus?: string
      govTab?: 'all' | 'pending' | 'completed'
    }) => {
      if (target.nav === 'discovery' && target.assetSlug) setDiscoveryTargetSlug(target.assetSlug)
      if (target.nav === 'trust') {
        setTrustStatusFilter(target.trustStatus ?? null)
        setTrustTargetSlug(target.assetSlug ?? null)
      }
      if (target.nav === 'observability') {
        setObsStatusFilter(target.obsStatus ?? null)
      }
      if (target.nav === 'governance') {
        setGovReviewTab(target.govTab ?? null)
      }
      if (target.incidentCode) {
        setSelectedIncidentCode(target.incidentCode)
      }
      setActiveNav(target.nav)
    },
    [],
  )

  const activeItem = NAV_ITEMS.find((item) => item.id === activeNav) ?? NAV_ITEMS[0]

  return (
    <div className="app-shell">
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>

      <Sidebar
        activeNav={activeNav}
        isOpen={isSidebarOpen}
        health={health}
        onSelectNav={setActiveNav}
        onClose={() => setIsSidebarOpen(false)}
      />

      <div className="app-main-column">
        <Topbar
          pageTitle={activeItem.label}
          activeNav={activeNav}
          health={health}
          onOpenMenu={() => setIsSidebarOpen(true)}
          onSelectNav={setActiveNav}
        />

        <SimulationBar
          status={simulationStatus}
          onChanged={handleSimulationChanged}
          onOpenIncident={handleOpenIncident}
        />

        <main id="main-content" className="main-content">
          {activeNav === 'overview' ? (
            <OverviewPage
              health={health}
              activities={activities}
              dataVersion={dataVersion}
              onRefreshHealth={() => void refreshHealth()}
              onSelectNav={setActiveNav}
              onNavigateWithFilter={handleNavigateWithFilter}
            />
          ) : activeNav === 'scenarios' ? (
            <ScenariosPage
              onScenarioActivated={(message) => {
                setDataVersion((v) => v + 1)
                recordActivity({
                  title: 'Dataset scenario switched',
                  detail: message,
                  tone: 'neutral',
                })
              }}
            />
          ) : activeNav === 'discovery' ? (
            <DataDiscoveryPage
              initialSelectedSlug={discoveryTargetSlug}
              onConsumedInitialSlug={() => setDiscoveryTargetSlug(null)}
            />
          ) : activeNav === 'lineage' ? (
            <DataLineagePage
              onOpenInDiscovery={handleOpenInDiscovery}
              initialIncidentCode={selectedIncidentCode}
              dataVersion={dataVersion}
            />
          ) : activeNav === 'observability' ? (
            <ObservabilityPage
              onOpenInDiscovery={handleOpenInDiscovery}
              onOpenLineage={() => handleOpenLineage()}
              initialStatusFilter={obsStatusFilter}
              onConsumedFilter={() => setObsStatusFilter(null)}
              dataVersion={dataVersion}
            />
          ) : activeNav === 'rca' ? (
            <RootCauseAnalysisPage
              onOpenInDiscovery={handleOpenInDiscovery}
              onOpenLineage={handleOpenLineage}
              onOpenObservability={() => setActiveNav('observability')}
              initialIncidentCode={selectedIncidentCode}
              dataVersion={dataVersion}
            />
          ) : activeNav === 'trust' ? (
            <TrustCenterPage
              onOpenInDiscovery={handleOpenInDiscovery}
              onOpenLineage={() => handleOpenLineage()}
              onOpenObservability={() => setActiveNav('observability')}
              onOpenRca={() => setActiveNav('rca')}
              initialStatusFilter={trustStatusFilter}
              initialAssetSlug={trustTargetSlug}
              onConsumedContext={() => {
                setTrustStatusFilter(null)
                setTrustTargetSlug(null)
              }}
              dataVersion={dataVersion}
            />
          ) : activeNav === 'governance' ? (
            <GovernancePage
              onOpenInDiscovery={handleOpenInDiscovery}
              onOpenLineage={() => handleOpenLineage()}
              onOpenObservability={() => setActiveNav('observability')}
              onOpenRca={() => setActiveNav('rca')}
              onOpenTrust={() => setActiveNav('trust')}
              initialReviewTab={govReviewTab}
              onConsumedTab={() => setGovReviewTab(null)}
              dataVersion={dataVersion}
            />
          ) : (
            <ModulePlaceholderPage
              spec={MODULE_PLACEHOLDERS[activeNav]}
              onBackToOverview={setActiveNav}
            />
          )}
        </main>

        <footer className="app-footer">
          <span>
            DATAPULSE <span className="footer-sep">·</span> TEAM NEXORA{' '}
            <span className="footer-sep">·</span> WCE HACKATHON 2027 (PS02)
          </span>
          <span>Live backend APIs &amp; PostgreSQL · Simulated demo telemetry</span>
        </footer>
      </div>
    </div>
  )
}
