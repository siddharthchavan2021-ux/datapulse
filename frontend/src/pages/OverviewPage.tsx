import { useCallback, useEffect, useState } from 'react'
import { AlertCircle, ArrowRight, CheckCircle2, RefreshCw, XCircle } from 'lucide-react'
import { EmptyState } from '../components/EmptyState'
import { NAV_ITEMS } from '../data/navigation'
import { getDashboardSummary, getTrustAssessments, listDatasetScenarios } from '../services/api'
import type { DatasetScenario } from '../services/api'
import type { ActivityEvent, NavId, SystemHealthSnapshot } from '../types/dashboard'
import type { DashboardSummary } from '../types/operations'
import type { TrustAssetAssessment } from '../types/trust'
import '../overview-modern.css'

interface OverviewPageProps {
  health: SystemHealthSnapshot
  activities: ActivityEvent[]
  dataVersion: number
  onRefreshHealth: () => void
  onSelectNav: (id: NavId) => void
  onNavigateWithFilter: (target: {
    nav: NavId
    assetSlug?: string
    incidentCode?: string
    obsStatus?: string
    trustStatus?: string
    govTab?: 'all' | 'pending' | 'completed'
  }) => void
}

const BAR_COLORS = ['#95A4FC', '#BAEDBD', '#1C1C1C', '#B1E3FF', '#A8C5DA']

function formatTimeShort(iso: string | null): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return '—'
  return d.toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  })
}

function shortAssetLabel(slug: string): string {
  return slug
    .replace(/^raw_/, '')
    .replace(/^stg_orders_enriched$/, 'stg_orders')
    .replace(/^daily_revenue_summary$/, 'daily_rev')
}

function initialsFromName(name: string): string {
  const parts = name
    .replace(/\./g, ' ')
    .trim()
    .split(/\s+/)
    .filter(Boolean)
  if (parts.length === 0) return 'RV'
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase()
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase()
}

function SegBar({
  label,
  count,
  total,
  color,
}: {
  label: string
  count: number
  total: number
  color: string
}) {
  const pct = total > 0 ? Math.round((count / total) * 100) : 0
  return (
    <div className="ov-seg-row">
      <span className="ov-seg-label">{label}</span>
      <div className="ov-seg-track" aria-hidden="true">
        <div className="ov-seg-fill" style={{ width: `${pct}%`, background: color }} />
      </div>
      <span className="ov-seg-count">
        {count}/{total}
      </span>
    </div>
  )
}

export function OverviewPage({
  health,
  activities,
  dataVersion,
  onRefreshHealth,
  onSelectNav,
  onNavigateWithFilter,
}: OverviewPageProps) {
  const [summary, setSummary] = useState<DashboardSummary | null>(null)
  const [trustAssets, setTrustAssets] = useState<TrustAssetAssessment[]>([])
  const [activeScenario, setActiveScenario] = useState<DatasetScenario | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const loadSummary = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const [summaryResp, trustResp, scenariosResp] = await Promise.all([
        getDashboardSummary(),
        getTrustAssessments().catch(() => null),
        listDatasetScenarios().catch(() => null),
      ])
      setSummary(summaryResp)
      if (trustResp) setTrustAssets(trustResp.items)
      if (scenariosResp) {
        const current =
          scenariosResp.items.find((s) => s.id === scenariosResp.active_scenario_id) ??
          scenariosResp.items[0] ??
          null
        setActiveScenario(current)
      }
    } catch (err: unknown) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to load dashboard summary from FastAPI.',
      )
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void loadSummary()
  }, [loadSummary, dataVersion])

  function handleRefreshAll() {
    onRefreshHealth()
    void loadSummary()
  }

  const m = summary?.metrics
  const moduleCards = NAV_ITEMS.filter((item) => item.id !== 'overview')

  const trustedPct =
    m && m.total_data_assets > 0
      ? Math.round((m.trusted_assets / m.total_data_assets) * 100)
      : 0
  const healthyPct =
    m && m.total_quality_checks > 0
      ? Math.round((m.healthy_quality_checks / m.total_quality_checks) * 100)
      : 0

  // Donut calculations (circumference = 2 * pi * 46 ≈ 289.03)
  const circ = 289.03
  const monTotal = summary?.monitoring_overview.total ?? 0
  const monHealthy = summary?.monitoring_overview.healthy ?? 0
  const monFailed = summary?.monitoring_overview.failed ?? 0
  const monWarning = summary?.monitoring_overview.warning ?? 0
  const hPct = monTotal > 0 ? (monHealthy / monTotal) * 100 : 0
  const fPct = monTotal > 0 ? (monFailed / monTotal) * 100 : 0
  const wPct = monTotal > 0 ? (monWarning / monTotal) * 100 : 0
  const hDash = (hPct / 100) * circ
  const fDash = (fPct / 100) * circ
  const wDash = (wPct / 100) * circ

  // Unique reviewers from recent decisions
  const reviewers = Array.from(
    new Set((summary?.recent_decisions ?? []).map((d) => d.reviewer_name).filter(Boolean)),
  ).slice(0, 4)

  const avgScore = summary?.metrics.average_trust_score ?? 78
  const currentEndY = Math.max(22, Math.min(148, 157 - (avgScore / 100) * 135))
  const midDipY = Math.min(150, currentEndY + (m && m.active_incidents > 0 ? 36 : 10))

  return (
    <div className="ov-modern-shell">
      {/* Main Content Canvas */}
      <div className="ov-modern-main">
        {/* Page Title Row */}
        <header className="ov-modern-header">
          <div>
            <h2 className="ov-modern-title">Operations &amp; Trust Overview</h2>
            <p className="ov-modern-subtitle">
              Can I trust this data for the decision I am about to make? Live infrastructure paired
              with synthetic demo telemetry.
            </p>
          </div>
          <div className="ov-modern-header-actions">
            {summary ? (
              <span className="ov-modern-updated">
                Updated {formatTimeShort(summary.refreshed_at)}
              </span>
            ) : null}
            <button
              type="button"
              className="ov-modern-btn-primary"
              onClick={handleRefreshAll}
              disabled={loading || health.isRefreshing}
            >
              <RefreshCw
                size={14}
                className={loading || health.isRefreshing ? 'spin' : undefined}
                aria-hidden="true"
              />
              {loading ? 'Refreshing…' : 'Refresh'}
            </button>
          </div>
        </header>

        {/* Active Dataset Scenario Banner */}
        {activeScenario ? (
          <section
            aria-label="Active dataset scenario"
            className="ov-slate-card"
            style={{
              flexDirection: 'row',
              flexWrap: 'wrap',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: 14,
              padding: '14px 18px',
              background:
                activeScenario.severity === 'critical'
                  ? '#FCEBE6'
                  : activeScenario.severity === 'warning'
                    ? '#FEF3DC'
                    : '#E6F4EC',
            }}
          >
            <div style={{ display: 'flex', flexDirection: 'column', gap: 4, minWidth: 220 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                <span className="ov-card-meta" style={{ fontWeight: 600, color: '#1C1C1C' }}>
                  ACTIVE DATASET:
                </span>
                <strong style={{ fontSize: 14 }}>{activeScenario.name}</strong>
                <span
                  className={`ov-pill ${
                    activeScenario.severity === 'critical'
                      ? 'err'
                      : activeScenario.severity === 'warning'
                        ? 'amber'
                        : 'sage'
                  }`}
                >
                  {activeScenario.severity}
                </span>
                <span className="ov-mono" style={{ fontSize: 12, color: '#525760' }}>
                  {activeScenario.primary_table}.csv · {activeScenario.actual_rows}/
                  {activeScenario.expected_rows} rows (
                  {activeScenario.expected_rows > 0
                    ? Math.round((activeScenario.actual_rows / activeScenario.expected_rows) * 100)
                    : 0}
                  %)
                </span>
              </div>
              <span style={{ fontSize: 12, color: '#525760' }}>
                {activeScenario.issues.length > 0
                  ? activeScenario.issues.join(' · ')
                  : activeScenario.description}
              </span>
            </div>
            <button
              type="button"
              className="ov-modern-btn-primary"
              onClick={() => onSelectNav('scenarios')}
            >
              Change Dataset
            </button>
          </section>
        ) : null}

        {error ? (
          <div className="ov-error-box">
            <EmptyState
              icon={<AlertCircle size={20} />}
              title="Could not load dashboard statistics"
              description={`${error}. Ensure FastAPI and the local database are running.`}
              action={
                <button
                  type="button"
                  className="ov-modern-btn-primary"
                  onClick={() => void loadSummary()}
                >
                  Retry Request
                </button>
              }
            />
          </div>
        ) : (
          <>
            {/* Top 4 Pastel KPI Cards */}
            <section aria-label="Primary trust metrics" className="ov-pastel-grid">
              <button
                type="button"
                className="ov-pastel-card blue"
                onClick={() => onNavigateWithFilter({ nav: 'discovery' })}
              >
                <span className="ov-pastel-label">Total Data Assets</span>
                <div className="ov-pastel-row">
                  <span className="ov-pastel-value">
                    {m ? String(m.total_data_assets) : '—'}
                  </span>
                  <span className="ov-pastel-meta">Synthetic</span>
                </div>
              </button>

              <button
                type="button"
                className="ov-pastel-card lavender"
                onClick={() =>
                  onNavigateWithFilter({ nav: 'trust', trustStatus: 'Trusted' })
                }
              >
                <span className="ov-pastel-label">Trusted Assets</span>
                <div className="ov-pastel-row">
                  <span className="ov-pastel-value">
                    {m ? String(m.trusted_assets) : '—'}
                  </span>
                  <span className="ov-pastel-meta sage">{trustedPct}% · ≥80</span>
                </div>
              </button>

              <button
                type="button"
                className="ov-pastel-card blue"
                onClick={() =>
                  onNavigateWithFilter({ nav: 'observability', obsStatus: 'healthy' })
                }
              >
                <span className="ov-pastel-label">Healthy Checks</span>
                <div className="ov-pastel-row">
                  <span className="ov-pastel-value">
                    {m ? `${m.healthy_quality_checks}/${m.total_quality_checks}` : '—'}
                  </span>
                  <span className="ov-pastel-meta sage">{healthyPct}% SLA</span>
                </div>
              </button>

              <button
                type="button"
                className="ov-pastel-card lavender"
                onClick={() => onNavigateWithFilter({ nav: 'rca' })}
              >
                <span className="ov-pastel-label">Active Incidents</span>
                <div className="ov-pastel-row">
                  <span className="ov-pastel-value">
                    {m ? String(m.active_incidents) : '—'}
                  </span>
                  <span
                    className={`ov-pastel-meta ${m && m.active_incidents > 0 ? 'err' : 'sage'}`}
                  >
                    {summary?.simulation.active_incident_code ??
                      (m && m.active_incidents > 0 ? 'Open' : 'Clear')}
                  </span>
                </div>
              </button>
            </section>

            {/* Secondary 5 KPI Strip */}
            <section
              aria-label="Secondary quality and review metrics"
              className="ov-secondary-grid"
            >
              <button
                type="button"
                className="ov-secondary-card"
                onClick={() =>
                  onNavigateWithFilter({ nav: 'trust', trustStatus: 'Needs Attention' })
                }
              >
                <span className="ov-secondary-label">Needs Attention</span>
                <span className="ov-secondary-val amber">
                  {m ? m.assets_requiring_attention : '—'}
                </span>
              </button>
              <button
                type="button"
                className="ov-secondary-card"
                onClick={() =>
                  onNavigateWithFilter({ nav: 'trust', trustStatus: 'Low Trust' })
                }
              >
                <span className="ov-secondary-label">Low Trust</span>
                <span className="ov-secondary-val err">
                  {m ? m.low_trust_assets : '—'}
                </span>
              </button>
              <button
                type="button"
                className="ov-secondary-card"
                onClick={() =>
                  onNavigateWithFilter({ nav: 'observability', obsStatus: 'failed' })
                }
              >
                <span className="ov-secondary-label">Failed Checks</span>
                <span className="ov-secondary-val err">
                  {m ? m.failed_quality_checks : '—'}
                </span>
              </button>
              <button
                type="button"
                className="ov-secondary-card"
                onClick={() =>
                  onNavigateWithFilter({ nav: 'observability', obsStatus: 'warning' })
                }
              >
                <span className="ov-secondary-label">Warning Checks</span>
                <span className="ov-secondary-val amber">
                  {m ? m.warning_quality_checks : '—'}
                </span>
              </button>
              <button
                type="button"
                className="ov-secondary-card"
                onClick={() =>
                  onNavigateWithFilter({ nav: 'governance', govTab: 'pending' })
                }
              >
                <span className="ov-secondary-label">Pending Reviews</span>
                <span className="ov-secondary-val amber">
                  {m ? m.pending_governance_reviews : '—'}
                </span>
              </button>
            </section>

            {/* Middle Row: Spline Trend Chart (8) + Trust Distribution (4) */}
            {summary ? (
              <section className="ov-chart-row-12 split-8-4">
                <article className="ov-slate-card">
                  <div className="ov-card-head">
                    <div className="ov-legend-inline">
                      <h3 className="ov-card-title">Trust Score Trend</h3>
                      <span className="ov-card-meta">Monitor Volume</span>
                      <span className="ov-card-meta">SLA Status</span>
                    </div>
                    <div className="ov-legend-inline">
                      <span className="ov-legend-item">
                        <span className="ov-legend-dot" style={{ background: '#1C1C1C' }} />
                        Current Batch
                      </span>
                      <span className="ov-legend-item">
                        <span className="ov-legend-dot" style={{ background: '#A8C5DA' }} />
                        Baseline
                      </span>
                    </div>
                  </div>
                  <svg
                    viewBox="0 0 600 200"
                    style={{ width: '100%', height: 192 }}
                    role="img"
                    aria-label={`Trust score trend averaging ${avgScore} out of 100`}
                  >
                    <text x="8" y="25" fill="#767C87" fontSize="11" fontFamily="Inter, sans-serif">
                      100
                    </text>
                    <text x="12" y="70" fill="#767C87" fontSize="11" fontFamily="Inter, sans-serif">
                      75
                    </text>
                    <text x="12" y="115" fill="#767C87" fontSize="11" fontFamily="Inter, sans-serif">
                      50
                    </text>
                    <text x="12" y="160" fill="#767C87" fontSize="11" fontFamily="Inter, sans-serif">
                      25
                    </text>
                    <line x1="40" y1="22" x2="585" y2="22" stroke="#EAECEF" strokeWidth="1" />
                    <line x1="40" y1="67" x2="585" y2="67" stroke="#EAECEF" strokeWidth="1" />
                    <line x1="40" y1="112" x2="585" y2="112" stroke="#EAECEF" strokeWidth="1" />
                    <line x1="40" y1="157" x2="585" y2="157" stroke="#EAECEF" strokeWidth="1" />
                    <path
                      d="M 45 42 C 120 40, 180 45, 250 38 C 320 32, 390 42, 460 35 C 510 31, 550 36, 580 33"
                      fill="none"
                      stroke="#A8C5DA"
                      strokeWidth="2"
                      strokeDasharray="4 4"
                    />
                    <path
                      d={`M 45 46 C 110 44, 170 48, 240 45 C 300 42, 360 ${midDipY}, 420 ${midDipY + 6} C 480 ${midDipY + 4}, 530 ${currentEndY + 8}, 580 ${currentEndY}`}
                      fill="none"
                      stroke="#1C1C1C"
                      strokeWidth="2.2"
                    />
                    <text x="50" y="188" fill="#767C87" fontSize="11" fontFamily="Inter, sans-serif">
                      T-3
                    </text>
                    <text x="155" y="188" fill="#767C87" fontSize="11" fontFamily="Inter, sans-serif">
                      T-2
                    </text>
                    <text x="260" y="188" fill="#767C87" fontSize="11" fontFamily="Inter, sans-serif">
                      T-1
                    </text>
                    <text x="365" y="188" fill="#767C87" fontSize="11" fontFamily="Inter, sans-serif">
                      Batch
                    </text>
                    <text x="470" y="188" fill="#767C87" fontSize="11" fontFamily="Inter, sans-serif">
                      Check
                    </text>
                    <text x="558" y="188" fill="#767C87" fontSize="11" fontFamily="Inter, sans-serif">
                      Now
                    </text>
                  </svg>
                </article>

                <article className="ov-slate-card">
                  <div className="ov-card-head">
                    <h3 className="ov-card-title">Trust Distribution</h3>
                    <span className="ov-card-meta">Avg {avgScore}/100</span>
                  </div>
                  <div className="ov-seg-list">
                    <SegBar
                      label="Trusted"
                      count={summary.trust_distribution.trusted}
                      total={summary.trust_distribution.total}
                      color="#1C1C1C"
                    />
                    <SegBar
                      label="Attention"
                      count={summary.trust_distribution.needs_attention}
                      total={summary.trust_distribution.total}
                      color="#95A4FC"
                    />
                    <SegBar
                      label="Low Trust"
                      count={summary.trust_distribution.low_trust}
                      total={summary.trust_distribution.total}
                      color="#9E3E26"
                    />
                    <hr className="ov-seg-divider" />
                    <SegBar
                      label="Healthy"
                      count={monHealthy}
                      total={monTotal}
                      color="#2E6B4E"
                    />
                    <SegBar
                      label="Warning"
                      count={monWarning}
                      total={monTotal}
                      color="#8A5A12"
                    />
                    <SegBar
                      label="Failed"
                      count={monFailed}
                      total={monTotal}
                      color="#9E3E26"
                    />
                  </div>
                </article>
              </section>
            ) : null}

            {/* Bottom Charts Row: Health Score by Asset (6) + Quality Check Donut (6) */}
            {summary ? (
              <section className="ov-chart-row-12 split-6-6">
                <article className="ov-slate-card">
                  <div className="ov-card-head">
                    <h3 className="ov-card-title">Health Score by Asset</h3>
                    <span className="ov-card-meta">Live DB</span>
                  </div>
                  <svg
                    viewBox="0 0 420 175"
                    style={{ width: '100%', height: 176 }}
                    role="img"
                    aria-label="Asset health score bar chart"
                  >
                    <text x="4" y="25" fill="#767C87" fontSize="11" fontFamily="Inter, sans-serif">
                      100
                    </text>
                    <text x="8" y="80" fill="#767C87" fontSize="11" fontFamily="Inter, sans-serif">
                      50
                    </text>
                    <text x="14" y="135" fill="#767C87" fontSize="11" fontFamily="Inter, sans-serif">
                      0
                    </text>
                    {(trustAssets.length > 0 ? trustAssets : []).slice(0, 5).map((asset, idx) => {
                      const x = 48 + idx * 74
                      const h = Math.max(8, (asset.overall_score / 100) * 116)
                      const y = 136 - h
                      return (
                        <g key={asset.slug}>
                          <rect
                            x={x}
                            y={y}
                            width="32"
                            height={h}
                            rx="8"
                            fill={BAR_COLORS[idx % BAR_COLORS.length]}
                          />
                          <text
                            x={x + 16}
                            y={y - 6}
                            textAnchor="middle"
                            fill="#525760"
                            fontSize="10"
                            fontFamily="JetBrains Mono, monospace"
                          >
                            {Math.round(asset.overall_score)}
                          </text>
                          <text
                            x={x + 16}
                            y={156}
                            textAnchor="middle"
                            fill="#767C87"
                            fontSize="11"
                            fontFamily="Inter, sans-serif"
                          >
                            {shortAssetLabel(asset.slug)}
                          </text>
                        </g>
                      )
                    })}
                  </svg>
                </article>

                <article className="ov-slate-card">
                  <div className="ov-card-head">
                    <h3 className="ov-card-title">Quality Check Breakdown</h3>
                    <span className="ov-card-meta">{monTotal} Monitors</span>
                  </div>
                  <div className="ov-donut-wrap">
                    <svg
                      viewBox="0 0 140 140"
                      style={{ width: 144, height: 144, flexShrink: 0 }}
                      role="img"
                      aria-label={`Donut chart: ${hPct.toFixed(1)}% Healthy, ${fPct.toFixed(1)}% Failed, ${wPct.toFixed(1)}% Warning`}
                    >
                      <circle
                        cx="70"
                        cy="70"
                        r="46"
                        fill="none"
                        stroke="#EAECEF"
                        strokeWidth="22"
                      />
                      <circle
                        cx="70"
                        cy="70"
                        r="46"
                        fill="none"
                        stroke="#1C1C1C"
                        strokeWidth="22"
                        strokeDasharray={`${hDash} ${circ}`}
                        strokeDashoffset="0"
                        transform="rotate(-90 70 70)"
                      />
                      <circle
                        cx="70"
                        cy="70"
                        r="46"
                        fill="none"
                        stroke="#B1E3FF"
                        strokeWidth="22"
                        strokeDasharray={`${fDash} ${circ}`}
                        strokeDashoffset={-hDash}
                        transform="rotate(-90 70 70)"
                      />
                      <circle
                        cx="70"
                        cy="70"
                        r="46"
                        fill="none"
                        stroke="#BAEDBD"
                        strokeWidth="22"
                        strokeDasharray={`${wDash} ${circ}`}
                        strokeDashoffset={-(hDash + fDash)}
                        transform="rotate(-90 70 70)"
                      />
                    </svg>
                    <div className="ov-donut-legend">
                      <div className="ov-donut-legend-row">
                        <span className="ov-legend-item">
                          <span className="ov-legend-dot" style={{ background: '#1C1C1C' }} />
                          Healthy Checks
                        </span>
                        <span className="ov-donut-pct">{hPct.toFixed(1)}%</span>
                      </div>
                      <div className="ov-donut-legend-row">
                        <span className="ov-legend-item">
                          <span className="ov-legend-dot" style={{ background: '#B1E3FF' }} />
                          Failed Checks
                        </span>
                        <span className="ov-donut-pct">{fPct.toFixed(1)}%</span>
                      </div>
                      <div className="ov-donut-legend-row">
                        <span className="ov-legend-item">
                          <span className="ov-legend-dot" style={{ background: '#BAEDBD' }} />
                          Warning Checks
                        </span>
                        <span className="ov-donut-pct">{wPct.toFixed(1)}%</span>
                      </div>
                    </div>
                  </div>
                </article>
              </section>
            ) : null}

            {/* Recent Governance Decisions Table */}
            {summary && summary.recent_decisions.length > 0 ? (
              <article className="ov-slate-card">
                <div className="ov-card-head">
                  <h3 className="ov-card-title">Recent Governance Decisions</h3>
                  <span className="ov-pill neutral">Audit Trail</span>
                </div>
                <div className="ov-table-box">
                  <table className="ov-modern-table">
                    <thead>
                      <tr>
                        <th scope="col">Time</th>
                        <th scope="col">Asset</th>
                        <th scope="col">Finding</th>
                        <th scope="col">Decision</th>
                        <th scope="col">Reviewer</th>
                      </tr>
                    </thead>
                    <tbody>
                      {summary.recent_decisions.map((d) => {
                        const tone =
                          d.decision === 'approved'
                            ? 'sage'
                            : d.decision === 'rejected'
                              ? 'err'
                              : 'amber'
                        return (
                          <tr key={d.id}>
                            <td className="ov-mono" style={{ color: '#5F6672' }}>
                              {formatTimeShort(d.decided_at)}
                            </td>
                            <td className="ov-mono">{d.asset_name}</td>
                            <td>{d.finding_title}</td>
                            <td>
                              <span className={`ov-pill ${tone}`}>
                                {d.decision.replace('_', ' ')}
                              </span>
                            </td>
                            <td style={{ color: '#525760' }}>{d.reviewer_name}</td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              </article>
            ) : null}
          </>
        )}

        {/* Platform Modules Shortcuts */}
        <section aria-label="Platform modules" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div className="ov-card-head">
            <h3 className="ov-card-title">Platform Modules</h3>
            <span className="ov-card-meta">Synthetic Demo Data</span>
          </div>
          <div className="ov-modules-grid">
            {moduleCards.map((item) => (
              <button
                key={item.id}
                type="button"
                className="ov-module-card"
                onClick={() => onSelectNav(item.id)}
              >
                <div className="ov-module-head">
                  <span>{item.label}</span>
                  <ArrowRight size={14} color="#5F6672" aria-hidden="true" />
                </div>
                <p className="ov-module-desc">{item.shortDescription}</p>
              </button>
            ))}
          </div>
        </section>
      </div>

      {/* Right-Hand Activity & Incidents Rail */}
      <aside className="ov-modern-rail" aria-label="Incidents, activity, and system status">
        {/* Incidents */}
        <section className="ov-rail-section">
          <div className="ov-card-head">
            <h3 className="ov-card-title">Incidents</h3>
            <span
              className={`ov-pill ${m && m.active_incidents > 0 ? 'err' : 'sage'}`}
            >
              {m ? `${m.active_incidents} Active` : '—'}
            </span>
          </div>
          {summary && summary.recent_incidents.length > 0 ? (
            <ul className="ov-rail-list">
              {summary.recent_incidents.slice(0, 4).map((inc) => (
                <li key={inc.incident_code}>
                  <button
                    type="button"
                    className="ov-rail-inc-btn"
                    onClick={() =>
                      onNavigateWithFilter({ nav: 'rca', incidentCode: inc.incident_code })
                    }
                  >
                    <span className={`ov-rail-icon ${inc.is_active ? 'err' : 'sage'}`}>
                      {inc.is_active ? (
                        <XCircle size={13} aria-hidden="true" />
                      ) : (
                        <CheckCircle2 size={13} aria-hidden="true" />
                      )}
                    </span>
                    <span>
                      <span className="ov-rail-inc-title">
                        {inc.incident_code}: {inc.title}
                      </span>
                      <span className="ov-rail-meta">
                        {formatTimeShort(inc.detected_at)} · {inc.affected_count} asset(s)
                      </span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <span className="ov-rail-meta">No incidents recorded.</span>
          )}

          {summary && summary.critical_assets.length > 0 ? (
            <div className="ov-rail-chips">
              {summary.critical_assets.map((asset) => (
                <button
                  key={asset.slug}
                  type="button"
                  className={`ov-rail-chip ${asset.overall_score < 60 ? 'err' : 'amber'}`}
                  onClick={() =>
                    onNavigateWithFilter({ nav: 'trust', assetSlug: asset.slug })
                  }
                >
                  {shortAssetLabel(asset.slug)} · {Math.round(asset.overall_score)}
                </button>
              ))}
            </div>
          ) : null}
        </section>

        {/* Activities */}
        <section className="ov-rail-section">
          <h3 className="ov-card-title">Activities</h3>
          <ul className="ov-rail-list">
            {activities.length > 0 ? (
              activities.slice(0, 5).map((ev) => {
                const dotTone =
                  ev.tone === 'success'
                    ? 'sage'
                    : ev.tone === 'error'
                      ? 'err'
                      : 'lavender'
                return (
                  <li key={ev.id} className="ov-act-item">
                    <span className={`ov-act-dot ${dotTone}`} aria-hidden="true" />
                    <div>
                      <span className="ov-rail-inc-title">{ev.title}</span>
                      <span className="ov-rail-meta">
                        {ev.timestamp} · {ev.detail}
                      </span>
                    </div>
                  </li>
                )
              })
            ) : (
              <li className="ov-rail-meta">No activity yet.</li>
            )}
          </ul>
        </section>

        {/* System Health & Reviewers */}
        <section className="ov-rail-section">
          <h3 className="ov-card-title">System &amp; Reviewers</h3>
          <div className="ov-sys-box">
            <div className="ov-sys-row">
              <span style={{ color: '#525760' }}>FastAPI</span>
              <span
                className="ov-mono"
                style={{
                  color: health.api.state === 'connected' ? '#2E6B4E' : '#9E3E26',
                }}
              >
                {health.api.latencyMs !== null ? `${health.api.latencyMs} ms · ` : ''}
                {health.api.state === 'connected'
                  ? 'Online'
                  : health.api.state === 'error'
                    ? 'Offline'
                    : 'Checking'}
              </span>
            </div>
            <div className="ov-sys-row">
              <span style={{ color: '#525760' }}>Database</span>
              <span
                className="ov-mono"
                style={{
                  color: health.database.state === 'connected' ? '#2E6B4E' : '#9E3E26',
                }}
              >
                {health.database.latencyMs !== null ? `${health.database.latencyMs} ms · ` : ''}
                {health.database.state === 'connected'
                  ? 'Online'
                  : health.database.state === 'error'
                    ? 'Offline'
                    : 'Checking'}
              </span>
            </div>
          </div>

          {reviewers.length > 0 ? (
            <div className="ov-rail-list">
              {reviewers.map((name, idx) => {
                const avatarTone = idx % 3 === 0 ? 'blue' : idx % 3 === 1 ? 'lavender' : 'sage'
                return (
                  <div key={name} className="ov-reviewer-row">
                    <span className={`ov-reviewer-avatar ${avatarTone}`}>
                      {initialsFromName(name)}
                    </span>
                    <span>{name}</span>
                  </div>
                )
              })}
            </div>
          ) : null}
        </section>
      </aside>
    </div>
  )
}
