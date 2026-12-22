import { useCallback, useEffect, useState } from 'react'
import {
  Activity,
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Database,
  GitBranch,
  Info,
  RefreshCw,
  Search,
  SearchCheck,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react'
import { EmptyState } from '../components/EmptyState'
import { KpiCard } from '../components/KpiCard'
import { SectionCard } from '../components/SectionCard'
import { StatusBadge } from '../components/StatusBadge'
import type { StatusBadgeVariant } from '../components/StatusBadge'
import {
  getAssetTrustDetail,
  getPurposeTrustAssessment,
  getTrustAssessments,
  getTrustPurposes,
} from '../services/api'
import type { PurposePolicyItem, PurposeTrustAssessment } from '../types/operations'
import type {
  EvidenceStatus,
  TrustAssetAssessment,
  TrustScoringRules,
  TrustStatus,
  TrustSummary,
} from '../types/trust'

interface TrustCenterPageProps {
  onOpenInDiscovery: (slug: string) => void
  onOpenLineage: () => void
  onOpenObservability: () => void
  onOpenRca: () => void
  initialStatusFilter?: string | null
  initialAssetSlug?: string | null
  onConsumedContext?: () => void
  dataVersion?: number
}

function trustStatusVariant(status: TrustStatus): StatusBadgeVariant {
  if (status === 'Trusted') return 'success'
  if (status === 'Needs Attention') return 'checking'
  return 'error'
}

function directStatusVariant(status: string): StatusBadgeVariant {
  if (status === 'healthy') return 'success'
  if (status === 'warning') return 'checking'
  if (status === 'failed') return 'error'
  return 'placeholder'
}

function directStatusLabel(status: string): string {
  if (status === 'healthy') return 'Direct: Healthy'
  if (status === 'warning') return 'Direct: Warning'
  if (status === 'failed') return 'Direct: Failed'
  return 'Direct: Incomplete Evidence'
}

function evidenceBadge(status: EvidenceStatus): { variant: StatusBadgeVariant; label: string } {
  switch (status) {
    case 'observed_healthy':
      return { variant: 'success', label: 'Observed Healthy' }
    case 'observed_warning':
      return { variant: 'checking', label: 'Observed Warning' }
    case 'observed_issue':
      return { variant: 'error', label: 'Observed Issue' }
    default:
      return { variant: 'placeholder', label: 'Missing Evidence' }
  }
}

function formatMetric(value: number, unit: string): string {
  if (unit === 'minutes') {
    return `${Number.isInteger(value) ? value : value.toFixed(1)} min`
  }
  return `${Math.round(value).toLocaleString()} rows`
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

export function TrustCenterPage({
  onOpenInDiscovery,
  onOpenLineage,
  onOpenObservability,
  onOpenRca,
  initialStatusFilter = null,
  initialAssetSlug = null,
  onConsumedContext,
  dataVersion = 0,
}: TrustCenterPageProps) {
  const [searchInput, setSearchInput] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [domainFilter, setDomainFilter] = useState('')

  const [summary, setSummary] = useState<TrustSummary | null>(null)
  const [rules, setRules] = useState<TrustScoringRules | null>(null)
  const [items, setItems] = useState<TrustAssetAssessment[]>([])
  const [domains, setDomains] = useState<string[]>([])
  const [statuses, setStatuses] = useState<string[]>([])

  const [selectedSlug, setSelectedSlug] = useState<string | null>(null)
  const [detail, setDetail] = useState<TrustAssetAssessment | null>(null)
  const [purposes, setPurposes] = useState<PurposePolicyItem[]>([])
  const [selectedPurpose, setSelectedPurpose] = useState('daily_revenue_reporting')
  const [reportingPeriod, setReportingPeriod] = useState<'latest' | 'verified_historical' | 'unverified_historical'>('latest')
  const [purposeResult, setPurposeResult] = useState<PurposeTrustAssessment | null>(null)
  const [purposeLoading, setPurposeLoading] = useState(false)

  const [listLoading, setListLoading] = useState(true)
  const [detailLoading, setDetailLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [detailError, setDetailError] = useState<string | null>(null)

  useEffect(() => {
    if (!initialStatusFilter && !initialAssetSlug) return
    if (initialStatusFilter) setStatusFilter(initialStatusFilter)
    if (initialAssetSlug) setSelectedSlug(initialAssetSlug)
    onConsumedContext?.()
  }, [initialStatusFilter, initialAssetSlug, onConsumedContext])

  useEffect(() => {
    void getTrustPurposes()
      .then((res) => setPurposes(res.purposes))
      .catch(() => setPurposes([]))
  }, [])

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedSearch(searchInput.trim())
    }, 200)
    return () => window.clearTimeout(timer)
  }, [searchInput])

  const loadList = useCallback(async () => {
    setListLoading(true)
    setError(null)
    try {
      const response = await getTrustAssessments({
        search: debouncedSearch || undefined,
        status: statusFilter || undefined,
        domain: domainFilter || undefined,
      })
      setSummary(response.summary)
      setRules(response.scoring_rules)
      setItems(response.items)
      setDomains(response.domains)
      setStatuses(response.statuses)
      setSelectedSlug((current) => {
        if (current && response.items.some((item) => item.slug === current)) {
          return current
        }
        return response.items[0]?.slug ?? null
      })
    } catch (err: unknown) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to load trust assessments from FastAPI.',
      )
      setItems([])
    } finally {
      setListLoading(false)
    }
  }, [debouncedSearch, statusFilter, domainFilter])

  useEffect(() => {
    void loadList()
  }, [loadList, dataVersion])

  useEffect(() => {
    if (!selectedSlug) {
      setPurposeResult(null)
      return
    }
    setPurposeLoading(true)
    const verified =
      reportingPeriod === 'verified_historical'
        ? true
        : reportingPeriod === 'unverified_historical'
          ? false
          : undefined
    const periodLabel =
      reportingPeriod === 'latest'
        ? 'latest'
        : reportingPeriod === 'verified_historical'
          ? 'BATCH-SEED-PREV-000 (verified)'
          : 'historical-unverified'
    void getPurposeTrustAssessment(selectedSlug, selectedPurpose, periodLabel, verified)
      .then((res) => setPurposeResult(res))
      .catch(() => setPurposeResult(null))
      .finally(() => setPurposeLoading(false))
  }, [selectedSlug, selectedPurpose, reportingPeriod, dataVersion])

  const loadDetail = useCallback(async (slug: string) => {
    setDetailLoading(true)
    setDetailError(null)
    try {
      const response = await getAssetTrustDetail(slug)
      setDetail(response.assessment)
      setRules(response.scoring_rules)
    } catch (err: unknown) {
      setDetailError(
        err instanceof Error
          ? err.message
          : 'Unable to retrieve asset trust breakdown.',
      )
      setDetail(null)
    } finally {
      setDetailLoading(false)
    }
  }, [])

  useEffect(() => {
    if (!selectedSlug) {
      setDetail(null)
      setDetailError(null)
      return
    }
    void loadDetail(selectedSlug)
  }, [selectedSlug, loadDetail])

  const hasFilters = Boolean(searchInput.trim() || statusFilter || domainFilter)

  function handleResetFilters() {
    setSearchInput('')
    setDebouncedSearch('')
    setStatusFilter('')
    setDomainFilter('')
  }

  return (
    <>
      <section className="page-intro" aria-label="Trust Center introduction">
        <div className="page-intro-copy">
          <p className="page-intro-eyebrow">Explainable Confidence · PostgreSQL 16</p>
          <h2 className="page-intro-title">Trust Center</h2>
          <p className="page-intro-subtitle">
            Transparent, deterministic asset trust scores computed directly from existing
            observability checks, lineage topology, and documented metadata.
          </p>
        </div>
        <div className="page-intro-actions">
          <StatusBadge variant="checking" label="Synthetic Demo Data" />
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => {
              void loadList()
              if (selectedSlug) void loadDetail(selectedSlug)
            }}
            disabled={listLoading}
          >
            <RefreshCw
              size={15}
              className={listLoading ? 'spin' : undefined}
              aria-hidden="true"
            />
            {listLoading ? 'Evaluating…' : 'Refresh Scores'}
          </button>
        </div>
      </section>

      <div className="data-notice rca-disclaimer-bar" role="note">
        <Info size={17} aria-hidden="true" />
        <div>
          <strong>Scope &amp; synthetic data notice:</strong>{' '}
          <span>
            All scores and checks use <strong>synthetic demo data</strong>. Data quality covers{' '}
            <strong>volume monitoring only</strong> (schema drift, null checks, and distribution
            validation are not implemented yet).{' '}
            <strong>Governance Approval: Not Recorded</strong> — metadata completeness is not a
            formal approval or certification.
          </span>
        </div>
      </div>

      <section className="kpi-grid" aria-label="Overall trust summary">
        <KpiCard
          label="Average Trust Score"
          value={summary ? `${summary.average_score}` : '—'}
          icon={<ShieldCheck size={18} />}
          statusLabel={summary ? `/ ${rules?.total_max ?? 100}` : 'Pending'}
          statusVariant="neutral"
          sourceNote={
            summary
              ? `${summary.total_assets} synthetic assets`
              : 'Awaiting API response'
          }
        />
        <KpiCard
          label="Trusted"
          value={summary ? String(summary.trusted_count) : '—'}
          icon={<CheckCircle2 size={18} />}
          statusLabel={rules ? `≥ ${rules.trusted_threshold}` : 'High'}
          statusVariant="success"
          sourceNote={
            summary && summary.assets_with_advisories_count > 0
              ? `${summary.assets_with_advisories_count} total with upstream advisory`
              : 'Complete direct evidence'
          }
        />
        <KpiCard
          label="Needs Attention"
          value={summary ? String(summary.needs_attention_count) : '—'}
          icon={<AlertTriangle size={18} />}
          statusLabel={
            rules ? `${rules.needs_attention_threshold}–${rules.trusted_threshold - 0.1}` : 'Warn'
          }
          statusVariant="checking"
          sourceNote={
            summary
              ? `${summary.missing_evidence_count} missing evidence`
              : 'Warning or incomplete'
          }
        />
        <KpiCard
          label="Low Trust"
          value={summary ? String(summary.low_trust_count) : '—'}
          icon={<ShieldAlert size={18} />}
          statusLabel={rules ? `< ${rules.needs_attention_threshold}` : 'Low'}
          statusVariant="error"
          sourceNote="Active observed issues"
        />
      </section>

      <SectionCard
        title="Asset Trust Assessments"
        subtitle={
          listLoading
            ? 'Calculating explainable trust scores from PostgreSQL…'
            : `Showing ${items.length} of ${summary?.total_assets ?? 0} assets (sorted lowest score first)`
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
          <div className="discovery-search">
            <Search size={15} className="search-icon" aria-hidden="true" />
            <label htmlFor="trust-search-input" className="sr-only">
              Search trust assessments
            </label>
            <input
              id="trust-search-input"
              type="search"
              className="search-input"
              placeholder="Search by asset name, schema, domain, or owner…"
              value={searchInput}
              onChange={(event) => setSearchInput(event.target.value)}
            />
          </div>

          <label className="sr-only" htmlFor="trust-status-filter">
            Filter by trust status
          </label>
          <select
            id="trust-status-filter"
            className="discovery-select"
            value={statusFilter}
            onChange={(event) => setStatusFilter(event.target.value)}
          >
            <option value="">All statuses</option>
            {statuses.map((st) => (
              <option key={st} value={st}>
                {st}
              </option>
            ))}
          </select>

          <label className="sr-only" htmlFor="trust-domain-filter">
            Filter by domain
          </label>
          <select
            id="trust-domain-filter"
            className="discovery-select"
            value={domainFilter}
            onChange={(event) => setDomainFilter(event.target.value)}
          >
            <option value="">All domains</option>
            {domains.map((dom) => (
              <option key={dom} value={dom}>
                {dom}
              </option>
            ))}
          </select>
        </div>

        {error ? (
          <EmptyState
            icon={<AlertCircle size={20} />}
            title="Could not load trust assessments"
            description={`${error}. Ensure FastAPI and PostgreSQL 16 are running locally.`}
            action={
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={() => void loadList()}
              >
                Retry Request
              </button>
            }
          />
        ) : listLoading ? (
          <div className="discovery-skeleton-list" aria-busy="true" aria-label="Loading trust scores">
            {[0, 1, 2, 3].map((row) => (
              <div key={row} className="discovery-skeleton-row" />
            ))}
          </div>
        ) : items.length === 0 ? (
          <EmptyState
            icon={<ShieldCheck size={20} />}
            title={hasFilters ? 'No matching trust assessments' : 'No assets to evaluate'}
            description={
              hasFilters
                ? 'Clear search, domain, or trust status filters to inspect all assets.'
                : 'No asset records were returned by /api/v1/trust.'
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
          <div className="discovery-layout">
            <div className="discovery-list-pane" role="listbox" aria-label="Trust assessment list">
              {items.map((item) => {
                const selected = item.slug === selectedSlug
                return (
                  <button
                    key={item.id}
                    type="button"
                    role="option"
                    aria-selected={selected}
                    className={`discovery-asset-card trust-asset-card status-${item.trust_status
                      .toLowerCase()
                      .replace(/\s+/g, '-')}${selected ? ' selected' : ''}`}
                    onClick={() => setSelectedSlug(item.slug)}
                  >
                    <div className="discovery-asset-top">
                      <div className="discovery-asset-titles">
                        <strong>{item.name}</strong>
                        <span>
                          {item.schema_name}.{item.name}
                        </span>
                      </div>
                      <span className="trust-score-pill">
                        {item.overall_score}
                        <small>/{item.max_score}</small>
                      </span>
                    </div>

                    <div className="obs-badge-group">
                      <StatusBadge
                        variant={trustStatusVariant(item.trust_status)}
                        label={item.trust_status}
                      />
                      <StatusBadge
                        variant={directStatusVariant(item.direct_monitoring_status)}
                        label={directStatusLabel(item.direct_monitoring_status)}
                      />
                    </div>

                    <div className="discovery-asset-meta">
                      <span>{item.domain}</span>
                      <span>
                        {item.has_upstream_advisory
                          ? `${item.upstream_risk_advisories.length} upstream advisory`
                          : 'No upstream advisory'}
                      </span>
                    </div>
                  </button>
                )
              })}
            </div>

            <div className="discovery-detail-pane" aria-live="polite">
              {detailError ? (
                <EmptyState
                  icon={<AlertCircle size={20} />}
                  title="Could not load asset trust detail"
                  description={detailError}
                  action={
                    selectedSlug ? (
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => void loadDetail(selectedSlug)}
                      >
                        Retry Detail
                      </button>
                    ) : undefined
                  }
                />
              ) : detailLoading || !detail ? (
                <div className="discovery-detail-loading" aria-busy="true">
                  <div className="discovery-skeleton-row" />
                  <div className="discovery-skeleton-row" style={{ height: 140 }} />
                </div>
              ) : (
                <article className="discovery-detail-body">
                  <header className="discovery-detail-header">
                    <div>
                      <div className="discovery-detail-eyebrow">
                        <code>
                          {detail.schema_name}.{detail.name}
                        </code>
                        <span>·</span>
                        <span>{detail.domain}</span>
                        <span>·</span>
                        <span>{detail.owner}</span>
                      </div>
                      <h3>{detail.name}</h3>
                    </div>
                    <div className="trust-detail-score-box">
                      <span>Overall Score</span>
                      <strong>
                        {detail.overall_score}
                        <small> / {detail.max_score}</small>
                      </strong>
                    </div>
                  </header>

                  <div className="obs-badge-group">
                    <StatusBadge
                      variant={trustStatusVariant(detail.trust_status)}
                      label={detail.trust_status}
                    />
                    <StatusBadge
                      variant={directStatusVariant(detail.direct_monitoring_status)}
                      label={directStatusLabel(detail.direct_monitoring_status)}
                    />
                    <StatusBadge
                      variant="placeholder"
                      label={detail.governance_approval_label}
                    />
                    {!detail.evidence_complete ? (
                      <StatusBadge variant="placeholder" label="Missing Evidence" />
                    ) : null}
                  </div>

                  <p className="obs-explanation">{detail.status_explanation}</p>

                  <section className="purpose-card" aria-label="Purpose-specific usage recommendation">
                    <div className="purpose-card-head">
                      <div>
                        <h4>Purpose-Specific Usage Recommendation</h4>
                        <p>
                          Separate policy-based advice answering: &ldquo;Can I trust this data for
                          the decision I am about to make?&rdquo;
                        </p>
                      </div>
                      <StatusBadge variant="neutral" label="Advisory Only" />
                    </div>
                    <div className="discovery-toolbar" style={{ marginBottom: 10 }}>
                      <label className="sr-only" htmlFor="trust-purpose-select">
                        Business purpose
                      </label>
                      <select
                        id="trust-purpose-select"
                        className="discovery-select"
                        value={selectedPurpose}
                        onChange={(e) => setSelectedPurpose(e.target.value)}
                      >
                        {purposes.length > 0 ? (
                          purposes.map((p) => (
                            <option key={p.key} value={p.key}>
                              {p.label}
                            </option>
                          ))
                        ) : (
                          <option value="daily_revenue_reporting">Daily Revenue Reporting</option>
                        )}
                      </select>
                      <label className="sr-only" htmlFor="trust-period-select">
                        Reporting period
                      </label>
                      <select
                        id="trust-period-select"
                        className="discovery-select"
                        value={reportingPeriod}
                        onChange={(e) =>
                          setReportingPeriod(
                            e.target.value as
                              | 'latest'
                              | 'verified_historical'
                              | 'unverified_historical',
                          )
                        }
                      >
                        <option value="latest">Latest Reporting Period</option>
                        <option value="verified_historical">Verified Historical Snapshot</option>
                        <option value="unverified_historical">Unverified Historical Period</option>
                      </select>
                    </div>
                    {purposeLoading ? (
                      <p className="lg-loading-note">Evaluating policy for selected purpose…</p>
                    ) : purposeResult ? (
                      <div className={`purpose-result rec-${purposeResult.recommendation.toLowerCase()}`}>
                        <div className="discovery-lineage-top">
                          <strong>{purposeResult.purpose_label}</strong>
                          <StatusBadge
                            variant={
                              purposeResult.recommendation === 'RECOMMENDED_FOR_USE'
                                ? 'success'
                                : purposeResult.recommendation === 'HOLD_FOR_REVIEW'
                                  ? 'error'
                                  : purposeResult.recommendation === 'USE_WITH_CAUTION'
                                    ? 'checking'
                                    : 'placeholder'
                            }
                            label={purposeResult.recommendation.replace(/_/g, ' ')}
                          />
                        </div>
                        <ul>
                          {purposeResult.reasons.map((r, i) => (
                            <li key={i}>{r}</li>
                          ))}
                        </ul>
                        {purposeResult.recommended_actions.length > 0 ? (
                          <p className="purpose-action">
                            <strong>Recommended action:</strong>{' '}
                            {purposeResult.recommended_actions.join(' ')}
                          </p>
                        ) : null}
                      </div>
                    ) : null}
                  </section>

                  <section className="discovery-subsection">
                    <div className="discovery-subsection-head">
                      <h4>Score Breakdown (4 Dimensions)</h4>
                      <span>Exact backend point contributions</span>
                    </div>
                    <div className="trust-dimensions-list">
                      {detail.dimensions.map((dim) => {
                        const pct =
                          dim.max_score > 0
                            ? Math.min(100, (dim.score / dim.max_score) * 100)
                            : 0
                        const evBadge = evidenceBadge(dim.evidence_status)
                        return (
                          <div key={dim.key} className={`trust-dim-card ev-${dim.evidence_status}`}>
                            <div className="trust-dim-top">
                              <div className="obs-badge-group">
                                <strong>{dim.label}</strong>
                                <StatusBadge variant={evBadge.variant} label={evBadge.label} />
                              </div>
                              <span className="trust-dim-points">
                                {dim.score} / {dim.max_score} pts
                              </span>
                            </div>
                            <div className="rca-factor-track" aria-hidden="true">
                              <div
                                className={`trust-dim-fill ev-${dim.evidence_status}`}
                                style={{ width: `${pct}%` }}
                              />
                            </div>
                            <p className="trust-dim-explanation">{dim.explanation}</p>
                            {dim.caveat ? (
                              <p className="trust-dim-caveat">
                                <Info size={12} aria-hidden="true" />
                                {dim.caveat}
                              </p>
                            ) : null}
                          </div>
                        )
                      })}
                    </div>
                  </section>

                  <section className="trust-advisory-box" aria-label="Upstream risk advisories">
                    <div className="trust-advisory-head">
                      <GitBranch size={15} aria-hidden="true" />
                      <strong>Upstream Risk Advisories (Separate from Direct Monitoring)</strong>
                    </div>
                    {detail.upstream_risk_advisories.length > 0 ? (
                      <>
                        <p>
                          This asset&apos;s own direct monitoring status is{' '}
                          <strong>{detail.direct_monitoring_status}</strong>. Separate upstream
                          dependencies currently show active alerts:
                        </p>
                        <ul className="trust-advisory-list">
                          {detail.upstream_risk_advisories.map((adv) => (
                            <li key={`${adv.asset_slug}-${adv.hop_distance}`} className="trust-advisory-item">
                              <div className="discovery-lineage-top">
                                <code>{adv.relationship_path}</code>
                                <StatusBadge
                                  variant={adv.monitor_status === 'failed' ? 'error' : 'checking'}
                                  label={`Hop ${adv.hop_distance} · ${adv.monitor_status}`}
                                />
                              </div>
                              <p>{adv.advisory_note}</p>
                            </li>
                          ))}
                        </ul>
                      </>
                    ) : (
                      <p>
                        No active upstream risk advisories. Direct monitoring status is{' '}
                        <strong>{detail.direct_monitoring_status}</strong>.
                      </p>
                    )}
                  </section>

                  <section className="discovery-subsection">
                    <div className="discovery-subsection-head">
                      <h4>Direct Monitoring Evidence</h4>
                      <span>{detail.direct_checks.length} active monitor(s)</span>
                    </div>
                    {detail.direct_checks.length > 0 ? (
                      <div className="table-scroll">
                        <table className="schema-table discovery-schema-table">
                          <thead>
                            <tr>
                              <th scope="col">Signal</th>
                              <th scope="col">Status</th>
                              <th scope="col">Expected</th>
                              <th scope="col">Observed</th>
                              <th scope="col">Detected At</th>
                            </tr>
                          </thead>
                          <tbody>
                            {detail.direct_checks.map((chk) => (
                              <tr key={chk.signal_type}>
                                <td className="mono-cell strong-cell">{chk.signal_type}</td>
                                <td>
                                  <StatusBadge
                                    variant={directStatusVariant(chk.status)}
                                    label={chk.status}
                                  />
                                </td>
                                <td className="mono-cell">
                                  {formatMetric(chk.expected_value, chk.expected_unit)}
                                </td>
                                <td className="mono-cell">
                                  {formatMetric(chk.observed_value, chk.expected_unit)}
                                </td>
                                <td className="mono-cell">{formatTimestamp(chk.detected_at)}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    ) : (
                      <p className="discovery-lineage-empty">
                        Missing monitoring evidence — no freshness or volume monitor rows exist for
                        this asset yet. Missing evidence is not classified as a failed check.
                      </p>
                    )}
                  </section>

                  <div className="rca-quick-actions">
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => onOpenInDiscovery(detail.slug)}
                    >
                      <Database size={13} aria-hidden="true" />
                      Data Discovery
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={onOpenLineage}
                    >
                      <GitBranch size={13} aria-hidden="true" />
                      Data Lineage
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={onOpenObservability}
                    >
                      <Activity size={13} aria-hidden="true" />
                      Observability
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={onOpenRca}
                    >
                      <SearchCheck size={13} aria-hidden="true" />
                      Root Cause Analysis
                    </button>
                  </div>
                </article>
              )}
            </div>
          </div>
        )}
      </SectionCard>

      {rules ? (
        <SectionCard
          title="Active Trust Scoring Rules"
          subtitle="Retrieved directly from the FastAPI backend configuration — zero hardcoded weights or thresholds in React."
          badge={<StatusBadge variant="neutral" label="Configurable" />}
        >
          <div className="trust-rules-grid">
            <div className="trust-rule-box">
              <span>Freshness Weight</span>
              <strong>{rules.freshness_max} pts</strong>
            </div>
            <div className="trust-rule-box">
              <span>Data Quality (Volume)</span>
              <strong>{rules.data_quality_max} pts</strong>
            </div>
            <div className="trust-rule-box">
              <span>Lineage &amp; Provenance</span>
              <strong>{rules.lineage_provenance_max} pts</strong>
            </div>
            <div className="trust-rule-box">
              <span>Governance Metadata</span>
              <strong>{rules.governance_metadata_max} pts</strong>
            </div>
            <div className="trust-rule-box">
              <span>Trusted Threshold</span>
              <strong>≥ {rules.trusted_threshold} / {rules.total_max}</strong>
            </div>
            <div className="trust-rule-box">
              <span>Needs Attention</span>
              <strong>
                {rules.needs_attention_threshold} – {rules.trusted_threshold - 0.1}
              </strong>
            </div>
          </div>
          <div className="trust-scope-notes">
            <p>
              <strong>Data quality scope:</strong> {rules.data_quality_scope_note}
            </p>
            <p>
              <strong>Governance scope:</strong> {rules.governance_scope_note}
            </p>
          </div>
        </SectionCard>
      ) : null}
    </>
  )
}
