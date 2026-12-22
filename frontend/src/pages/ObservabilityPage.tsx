import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Activity,
  AlertCircle,
  AlertTriangle,
  ArrowUpDown,
  CheckCircle2,
  Clock,
  Database,
  GitBranch,
  Info,
  RefreshCw,
  XCircle,
} from 'lucide-react'
import { EmptyState } from '../components/EmptyState'
import { KpiCard } from '../components/KpiCard'
import { SectionCard } from '../components/SectionCard'
import { StatusBadge } from '../components/StatusBadge'
import type { StatusBadgeVariant } from '../components/StatusBadge'
import { getObservabilityChecks, getObservabilityHistory, listReconciliationRecords } from '../services/api'
import type { ReconciliationItem } from '../types/operations'
import type {
  MonitorStatus,
  MonitoringCheck,
  ObservabilityFacetAsset,
  ObservabilitySummary,
} from '../types/observability'

interface ObservabilityPageProps {
  onOpenInDiscovery: (slug: string) => void
  onOpenLineage: () => void
  initialStatusFilter?: string | null
  onConsumedFilter?: () => void
  dataVersion?: number
}

function getStatusBadge(status: MonitorStatus): { variant: StatusBadgeVariant; label: string } {
  if (status === 'healthy') return { variant: 'success', label: 'Healthy' }
  if (status === 'warning') return { variant: 'checking', label: 'Warning' }
  return { variant: 'error', label: 'Failed' }
}

function formatSignalLabel(signal: string): string {
  return signal.charAt(0).toUpperCase() + signal.slice(1)
}

function formatMetricValue(value: number, unit: string): string {
  if (unit === 'minutes') {
    return `${Number.isInteger(value) ? value : value.toFixed(1)} min`
  }
  return `${Math.round(value).toLocaleString()} rows`
}

function formatThresholds(check: MonitoringCheck): string {
  if (check.expected_unit === 'minutes') {
    return `Warn ≥ ${check.warning_threshold} min · Fail ≥ ${check.failure_threshold} min`
  }
  return `Warn ≥ ${check.warning_threshold}% drop · Fail ≥ ${check.failure_threshold}% drop`
}

function formatTimestamp(iso: string): string {
  const parsed = new Date(iso)
  if (Number.isNaN(parsed.getTime())) return '—'
  return parsed.toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    timeZoneName: 'short',
  })
}

export function ObservabilityPage({
  onOpenInDiscovery,
  onOpenLineage,
  initialStatusFilter = null,
  onConsumedFilter,
  dataVersion = 0,
}: ObservabilityPageProps) {
  const [assetFilter, setAssetFilter] = useState('')
  const [signalFilter, setSignalFilter] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [historyOrder, setHistoryOrder] = useState<'asc' | 'desc'>('asc')

  const [checks, setChecks] = useState<MonitoringCheck[]>([])
  const [summary, setSummary] = useState<ObservabilitySummary | null>(null)
  const [assetFacets, setAssetFacets] = useState<ObservabilityFacetAsset[]>([])
  const [signalFacets, setSignalFacets] = useState<string[]>([])
  const [historyRows, setHistoryRows] = useState<MonitoringCheck[]>([])
  const [sparkHistoryRows, setSparkHistoryRows] = useState<MonitoringCheck[]>([])
  const [reconRows, setReconRows] = useState<ReconciliationItem[]>([])

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!initialStatusFilter) return
    setStatusFilter(initialStatusFilter)
    onConsumedFilter?.()
  }, [initialStatusFilter, onConsumedFilter])

  const loadData = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const filters = {
        asset: assetFilter || undefined,
        signal_type: signalFilter || undefined,
        status: statusFilter || undefined,
      }
      const [latestResp, filteredHistoryResp, allChronoResp, reconResp] = await Promise.all([
        getObservabilityChecks(filters),
        getObservabilityHistory({ ...filters, order: historyOrder, limit: 80 }),
        getObservabilityHistory({ order: 'asc', limit: 200 }),
        listReconciliationRecords(false),
      ])
      setChecks(latestResp.items)
      setSummary(latestResp.summary)
      setAssetFacets(latestResp.assets)
      setSignalFacets(latestResp.signal_types)
      setHistoryRows(filteredHistoryResp.items)
      setSparkHistoryRows(allChronoResp.items)
      setReconRows(reconResp.items)
    } catch (err: unknown) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to load observability checks from FastAPI.',
      )
      setChecks([])
      setHistoryRows([])
    } finally {
      setLoading(false)
    }
  }, [assetFilter, signalFilter, statusFilter, historyOrder])

  useEffect(() => {
    void loadData()
  }, [loadData, dataVersion])

  const sparkByConfigId = useMemo(() => {
    const grouped = new Map<number, MonitoringCheck[]>()
    for (const row of sparkHistoryRows) {
      const list = grouped.get(row.config_id) ?? []
      list.push(row)
      grouped.set(row.config_id, list)
    }
    return grouped
  }, [sparkHistoryRows])

  const hasFilters = Boolean(assetFilter || signalFilter || statusFilter)

  function handleResetFilters() {
    setAssetFilter('')
    setSignalFilter('')
    setStatusFilter('')
  }

  return (
    <>
      <section className="page-intro" aria-label="Operational observability introduction">
        <div className="page-intro-copy">
          <p className="page-intro-eyebrow">Freshness &amp; Volume · PostgreSQL 16</p>
          <h2 className="page-intro-title">Operational Observability</h2>
          <p className="page-intro-subtitle">
            Threshold-evaluated freshness and volume checks across all five cataloged assets, with
            persisted four-interval monitoring history and reproducible demo anomalies.
          </p>
        </div>
        <div className="page-intro-actions">
          <StatusBadge variant="checking" label="Synthetic Demo Telemetry" />
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => void loadData()}
            disabled={loading}
          >
            <RefreshCw size={15} className={loading ? 'spin' : undefined} aria-hidden="true" />
            {loading ? 'Loading…' : 'Refresh Checks'}
          </button>
        </div>
      </section>

      <div className="data-notice" role="note">
        <Info size={16} aria-hidden="true" />
        <div>
          <strong>Synthetic demo monitoring:</strong>{' '}
          <span>
            All monitor baselines, observed metrics, timestamps, and injected issues below are{' '}
            <strong>synthetic demo records</strong> stored in PostgreSQL 16 (
            <code>/api/v1/observability</code>) — not real production pipeline telemetry. Statuses
            are computed from configurable thresholds.
          </span>
        </div>
      </div>

      <section className="kpi-grid" aria-label="Observability summary metrics">
        <KpiCard
          label="Total Monitors"
          value={summary ? String(summary.total_monitors) : '—'}
          icon={<Activity size={18} />}
          statusLabel="Synthetic"
          statusVariant="neutral"
          sourceNote="5 assets × 2 signals"
        />
        <KpiCard
          label="Healthy"
          value={summary ? String(summary.healthy_count) : '—'}
          icon={<CheckCircle2 size={18} />}
          statusLabel="Within SLA"
          statusVariant="success"
          sourceNote="Below warning threshold"
        />
        <KpiCard
          label="Warning"
          value={summary ? String(summary.warning_count) : '—'}
          icon={<AlertTriangle size={18} />}
          statusLabel="Needs Review"
          statusVariant="checking"
          sourceNote="Crossed warning threshold"
        />
        <KpiCard
          label="Failed"
          value={summary ? String(summary.failed_count) : '—'}
          icon={<XCircle size={18} />}
          statusLabel="Breached"
          statusVariant="error"
          sourceNote={
            summary
              ? `${summary.injected_issue_count} injected demo flags`
              : 'Past failure threshold'
          }
        />
      </section>

      <SectionCard
        title="Latest Monitor Results"
        subtitle={
          loading
            ? 'Querying latest monitor checks from PostgreSQL…'
            : `Showing ${checks.length} of ${summary?.total_monitors ?? 0} latest checks (sorted Failed → Warning → Healthy)`
        }
        badge={<StatusBadge variant="success" label="API Connected" />}
        actions={
          hasFilters ? (
            <button type="button" className="btn btn-secondary btn-sm" onClick={handleResetFilters}>
              Reset Filters
            </button>
          ) : undefined
        }
      >
        <div className="discovery-toolbar">
          <label className="sr-only" htmlFor="obs-asset-filter">
            Filter by asset
          </label>
          <select
            id="obs-asset-filter"
            className="discovery-select"
            value={assetFilter}
            onChange={(event) => setAssetFilter(event.target.value)}
          >
            <option value="">All assets</option>
            {assetFacets.map((item) => (
              <option key={item.slug} value={item.slug}>
                {item.name}
              </option>
            ))}
          </select>

          <label className="sr-only" htmlFor="obs-signal-filter">
            Filter by signal type
          </label>
          <select
            id="obs-signal-filter"
            className="discovery-select"
            value={signalFilter}
            onChange={(event) => setSignalFilter(event.target.value)}
          >
            <option value="">All signals</option>
            {signalFacets.map((signal) => (
              <option key={signal} value={signal}>
                {formatSignalLabel(signal)}
              </option>
            ))}
          </select>

          <label className="sr-only" htmlFor="obs-status-filter">
            Filter by status
          </label>
          <select
            id="obs-status-filter"
            className="discovery-select"
            value={statusFilter}
            onChange={(event) => setStatusFilter(event.target.value)}
          >
            <option value="">All statuses</option>
            <option value="failed">Failed</option>
            <option value="warning">Warning</option>
            <option value="healthy">Healthy</option>
          </select>
        </div>

        {error ? (
          <EmptyState
            icon={<AlertCircle size={20} />}
            title="Could not load monitoring results"
            description={`${error}. Ensure FastAPI and PostgreSQL 16 are running locally.`}
            action={
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={() => void loadData()}
              >
                Retry Request
              </button>
            }
          />
        ) : loading ? (
          <div className="discovery-skeleton-list" aria-busy="true" aria-label="Loading monitors">
            {[0, 1, 2, 3].map((idx) => (
              <div key={idx} className="discovery-skeleton-row" style={{ height: 112 }} />
            ))}
          </div>
        ) : checks.length === 0 ? (
          <EmptyState
            icon={<Activity size={20} />}
            title={hasFilters ? 'No monitors match these filters' : 'No monitoring checks found'}
            description={
              hasFilters
                ? 'Reset asset, signal type, or status filters to view all 10 monitors.'
                : 'No synthetic monitoring records were returned by /api/v1/observability.'
            }
            action={
              hasFilters ? (
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={handleResetFilters}
                >
                  Clear Filters
                </button>
              ) : undefined
            }
          />
        ) : (
          <div className="obs-cards-grid">
            {checks.map((check) => {
              const badge = getStatusBadge(check.status)
              const spark = sparkByConfigId.get(check.config_id) ?? []
              return (
                <article
                  key={check.id}
                  className={`obs-check-card status-${check.status}`}
                  aria-label={`${check.asset_name} ${check.signal_type} check`}
                >
                  <header className="obs-check-head">
                    <div>
                      <div className="obs-check-title-row">
                        <h3>{check.asset_name}</h3>
                        <span className="obs-signal-pill">{formatSignalLabel(check.signal_type)}</span>
                      </div>
                      <span className="obs-check-sub">
                        {check.schema_name}.{check.asset_name} · {check.update_frequency}
                      </span>
                    </div>
                    <div className="obs-badge-group">
                      {check.is_injected_issue ? (
                        <span className="obs-injected-pill">Injected Demo Issue</span>
                      ) : null}
                      <StatusBadge variant={badge.variant} label={badge.label} />
                    </div>
                  </header>

                  <div className="obs-metrics-row">
                    <div className="obs-metric-box">
                      <span>Expected</span>
                      <strong>
                        {check.expected_unit === 'minutes' ? '≤ ' : ''}
                        {formatMetricValue(check.expected_value, check.expected_unit)}
                      </strong>
                    </div>
                    <div className="obs-metric-box">
                      <span>Observed</span>
                      <strong className={`obs-observed-${check.status}`}>
                        {formatMetricValue(check.observed_value, check.expected_unit)}
                      </strong>
                    </div>
                    <div className="obs-metric-box">
                      <span>Deviation</span>
                      <strong>
                        {check.deviation_pct !== null
                          ? `${check.deviation_pct > 0 ? '+' : ''}${check.deviation_pct.toFixed(1)}%`
                          : '—'}
                      </strong>
                    </div>
                    <div className="obs-metric-box">
                      <span>4-Run Trend</span>
                      <div className="obs-spark-strip" aria-label="Four-interval status progression">
                        {spark.map((pt) => (
                          <span
                            key={pt.id}
                            className={`obs-spark-dot status-${pt.status}`}
                            title={`${formatTimestamp(pt.detected_at)} · ${pt.status.toUpperCase()} · ${formatMetricValue(pt.observed_value, pt.expected_unit)}`}
                          />
                        ))}
                      </div>
                    </div>
                  </div>

                  <p className="obs-explanation">{check.explanation}</p>

                  {check.correlated_upstream_issues.length > 0 ? (
                    <div className="obs-correlation-box" role="note">
                      <GitBranch size={14} aria-hidden="true" />
                      <div>
                        <strong>Upstream lineage correlation (does not prove causation)</strong>
                        <ul>
                          {check.correlated_upstream_issues.map((issue) => (
                            <li key={`${issue.asset_slug}-${issue.signal_type}`}>
                              <code>{issue.asset_name}</code> ({issue.relationship_type}) has a{' '}
                              <strong>{issue.status}</strong> {issue.signal_type} signal.
                            </li>
                          ))}
                        </ul>
                      </div>
                    </div>
                  ) : null}

                  <footer className="obs-check-foot">
                    <span className="obs-thresholds">{formatThresholds(check)}</span>
                    <div className="obs-foot-right">
                      <span className="obs-time">
                        <Clock size={12} aria-hidden="true" />
                        {formatTimestamp(check.detected_at)}
                      </span>
                      <button
                        type="button"
                        className="obs-inline-link"
                        onClick={() => onOpenInDiscovery(check.asset_slug)}
                      >
                        <Database size={12} aria-hidden="true" />
                        Discovery
                      </button>
                      <button
                        type="button"
                        className="obs-inline-link"
                        onClick={onOpenLineage}
                      >
                        <GitBranch size={12} aria-hidden="true" />
                        Lineage
                      </button>
                    </div>
                  </footer>
                </article>
              )
            })}
          </div>
        )}
      </SectionCard>

      <SectionCard
        title="Source-to-Destination Reconciliation"
        subtitle="Batch-level evidence distinguishing incomplete ingestion from genuine business decline, missing source counts, or legitimate filtering."
        badge={<StatusBadge variant="neutral" label={`${reconRows.length} batches`} />}
      >
        {reconRows.length > 0 ? (
          <div className="table-scroll">
            <table className="schema-table discovery-schema-table obs-history-table">
              <thead>
                <tr>
                  <th scope="col">Batch</th>
                  <th scope="col">Destination</th>
                  <th scope="col">Source → Expected → Dest</th>
                  <th scope="col">Rate</th>
                  <th scope="col">Diagnosis</th>
                  <th scope="col">Explanation</th>
                </tr>
              </thead>
              <tbody>
                {reconRows.slice(0, 8).map((rec) => {
                  const recVariant: StatusBadgeVariant =
                    rec.status === 'matched' || rec.status === 'legitimate_transformation'
                      ? 'success'
                      : rec.status === 'mismatch' || rec.status === 'content_mismatch'
                        ? 'error'
                        : 'checking'
                  return (
                    <tr key={rec.id}>
                      <td className="mono-cell">
                        <strong>{rec.batch_id}</strong>
                        {rec.is_latest ? (
                          <div style={{ fontSize: '0.62rem', color: 'var(--dp-success)' }}>
                            Latest
                          </div>
                        ) : null}
                      </td>
                      <td className="mono-cell strong-cell">
                        {rec.destination_name}
                        <div style={{ fontSize: '0.64rem', color: 'var(--dp-text-muted)' }}>
                          {rec.source_label}
                        </div>
                      </td>
                      <td className="mono-cell">
                        {rec.source_record_count !== null
                          ? rec.source_record_count.toLocaleString()
                          : 'N/A'}{' '}
                        →{' '}
                        {rec.expected_destination_count !== null
                          ? rec.expected_destination_count.toLocaleString()
                          : 'N/A'}{' '}
                        →{' '}
                        {rec.destination_record_count !== null
                          ? rec.destination_record_count.toLocaleString()
                          : 'N/A'}
                      </td>
                      <td className="mono-cell">
                        {rec.reconciliation_rate_pct !== null
                          ? `${rec.reconciliation_rate_pct.toFixed(2)}%`
                          : '—'}
                      </td>
                      <td>
                        <StatusBadge variant={recVariant} label={rec.diagnosis_label} />
                      </td>
                      <td>{rec.explanation}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState
            icon={<Activity size={18} />}
            title="No reconciliation batches recorded"
            description="Run a simulation scenario to generate source-to-destination batch evidence."
          />
        )}
      </SectionCard>

      <SectionCard
        title="Monitoring History"
        subtitle={`Persisted four-interval synthetic check history from PostgreSQL (${historyRows.length} rows shown).`}
        badge={<StatusBadge variant="neutral" label={historyOrder === 'asc' ? 'Oldest → Newest' : 'Newest → Oldest'} />}
        actions={
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => setHistoryOrder((prev) => (prev === 'asc' ? 'desc' : 'asc'))}
          >
            <ArrowUpDown size={14} aria-hidden="true" />
            {historyOrder === 'asc' ? 'Newest First' : 'Chronological'}
          </button>
        }
      >
        {loading ? (
          <div className="discovery-skeleton-row" style={{ height: 120 }} aria-busy="true" />
        ) : historyRows.length === 0 ? (
          <EmptyState
            icon={<Clock size={20} />}
            title="No monitoring history rows"
            description="Adjust filters above or check backend connectivity."
          />
        ) : (
          <div className="table-scroll">
            <table className="schema-table discovery-schema-table obs-history-table">
              <thead>
                <tr>
                  <th scope="col">Detected At</th>
                  <th scope="col">Interval</th>
                  <th scope="col">Asset</th>
                  <th scope="col">Signal</th>
                  <th scope="col">Status</th>
                  <th scope="col">Expected</th>
                  <th scope="col">Observed</th>
                  <th scope="col">Explanation</th>
                </tr>
              </thead>
              <tbody>
                {historyRows.map((row) => {
                  const badge = getStatusBadge(row.status)
                  return (
                    <tr key={row.id}>
                      <td className="mono-cell">{formatTimestamp(row.detected_at)}</td>
                      <td className="mono-cell">{row.run_key.replace('seed-obs-', '')}</td>
                      <td className="mono-cell strong-cell">{row.asset_name}</td>
                      <td>{formatSignalLabel(row.signal_type)}</td>
                      <td>
                        <StatusBadge variant={badge.variant} label={badge.label} />
                      </td>
                      <td className="mono-cell">
                        {formatMetricValue(row.expected_value, row.expected_unit)}
                      </td>
                      <td className="mono-cell">
                        {formatMetricValue(row.observed_value, row.expected_unit)}
                      </td>
                      <td>{row.explanation}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>
    </>
  )
}
