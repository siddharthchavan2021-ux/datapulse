import { useCallback, useEffect, useState } from 'react'
import {
  Activity,
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  Database,
  GitBranch,
  History,
  Info,
  RefreshCw,
  Scale,
  SearchCheck,
  ShieldCheck,
  UserCheck,
  XCircle,
} from 'lucide-react'
import { EmptyState } from '../components/EmptyState'
import { KpiCard } from '../components/KpiCard'
import { SectionCard } from '../components/SectionCard'
import { StatusBadge } from '../components/StatusBadge'
import type { StatusBadgeVariant } from '../components/StatusBadge'
import {
  getGovernanceFindingDetail,
  getGovernanceFindings,
  getGovernanceHistory,
  submitGovernanceDecision,
} from '../services/api'
import type {
  GovernanceAuditItem,
  GovernanceDecisionValue,
  GovernanceFacetAsset,
  GovernanceFindingDetail,
  GovernanceFindingSummary,
  GovernanceSummaryCounts,
} from '../types/governance'

interface GovernancePageProps {
  onOpenInDiscovery: (slug: string) => void
  onOpenLineage: () => void
  onOpenObservability: () => void
  onOpenRca: () => void
  onOpenTrust: () => void
  initialReviewTab?: 'all' | 'pending' | 'completed' | null
  onConsumedTab?: () => void
  dataVersion?: number
}

function statusBadge(status: string): { variant: StatusBadgeVariant; label: string } {
  switch (status) {
    case 'approved':
      return { variant: 'success', label: 'Approved' }
    case 'rejected':
      return { variant: 'error', label: 'Rejected' }
    case 'needs_review':
      return { variant: 'checking', label: 'Needs Review' }
    default:
      return { variant: 'placeholder', label: 'Pending' }
  }
}

function severityBadge(severity: string): StatusBadgeVariant {
  if (severity === 'critical') return 'error'
  if (severity === 'warning') return 'checking'
  return 'neutral'
}

function formatCategory(value: string): string {
  return value.replace(/_/g, ' ').replace(/\b\w/g, (ch) => ch.toUpperCase())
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

function formatEvidenceValue(value: unknown): string {
  if (value === null || value === undefined) return '—'
  if (typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean') {
    return String(value)
  }
  if (Array.isArray(value)) {
    if (value.length === 0) return 'None'
    return value
      .map((entry) =>
        typeof entry === 'object' && entry !== null
          ? Object.entries(entry)
              .map(([k, v]) => `${k}: ${String(v)}`)
              .join(' · ')
          : String(entry),
      )
      .join(' | ')
  }
  return Object.entries(value as Record<string, unknown>)
    .map(([k, v]) => `${k}: ${formatEvidenceValue(v)}`)
    .join(' · ')
}

export function GovernancePage({
  onOpenInDiscovery,
  onOpenLineage,
  onOpenObservability,
  onOpenRca,
  onOpenTrust,
  initialReviewTab = null,
  onConsumedTab,
  dataVersion = 0,
}: GovernancePageProps) {
  const [reviewTab, setReviewTab] = useState<'all' | 'pending' | 'completed'>('all')
  const [statusFilter, setStatusFilter] = useState('')
  const [severityFilter, setSeverityFilter] = useState('')
  const [assetFilter, setAssetFilter] = useState('')

  const [findings, setFindings] = useState<GovernanceFindingSummary[]>([])
  const [summary, setSummary] = useState<GovernanceSummaryCounts | null>(null)
  const [assetFacets, setAssetFacets] = useState<GovernanceFacetAsset[]>([])
  const [historyItems, setHistoryItems] = useState<GovernanceAuditItem[]>([])

  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [detail, setDetail] = useState<GovernanceFindingDetail | null>(null)

  const [listLoading, setListLoading] = useState(true)
  const [detailLoading, setDetailLoading] = useState(false)
  const [listError, setListError] = useState<string | null>(null)
  const [detailError, setDetailError] = useState<string | null>(null)

  const [reviewerName, setReviewerName] = useState('')
  const [reviewerNote, setReviewerNote] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [submitSuccess, setSubmitSuccess] = useState<string | null>(null)

  const loadWorkspace = useCallback(async () => {
    setListLoading(true)
    setListError(null)
    try {
      const [listResp, historyResp] = await Promise.all([
        getGovernanceFindings({
          status: statusFilter || undefined,
          severity: severityFilter || undefined,
          asset: assetFilter || undefined,
          review_state: reviewTab === 'all' ? undefined : reviewTab,
        }),
        getGovernanceHistory(100),
      ])
      setFindings(listResp.items)
      setSummary(listResp.summary)
      setAssetFacets(listResp.assets)
      setHistoryItems(historyResp.items)
      setSelectedId((current) => {
        if (current && listResp.items.some((item) => item.id === current)) {
          return current
        }
        return listResp.items[0]?.id ?? null
      })
    } catch (err: unknown) {
      setListError(
        err instanceof Error
          ? err.message
          : 'Unable to load governance findings from FastAPI.',
      )
      setFindings([])
    } finally {
      setListLoading(false)
    }
  }, [statusFilter, severityFilter, assetFilter, reviewTab])

  useEffect(() => {
    if (!initialReviewTab) return
    setReviewTab(initialReviewTab)
    onConsumedTab?.()
  }, [initialReviewTab, onConsumedTab])

  useEffect(() => {
    void loadWorkspace()
  }, [loadWorkspace, dataVersion])

  const loadDetail = useCallback(async (findingId: number) => {
    setDetailLoading(true)
    setDetailError(null)
    try {
      const response = await getGovernanceFindingDetail(findingId)
      setDetail(response)
    } catch (err: unknown) {
      setDetailError(
        err instanceof Error
          ? err.message
          : 'Unable to load governance finding details.',
      )
      setDetail(null)
    } finally {
      setDetailLoading(false)
    }
  }, [])

  useEffect(() => {
    if (selectedId === null) {
      setDetail(null)
      setDetailError(null)
      return
    }
    setFormError(null)
    setSubmitSuccess(null)
    void loadDetail(selectedId)
  }, [selectedId, loadDetail])

  async function handleSubmitDecision(decision: GovernanceDecisionValue) {
    if (selectedId === null) return
    setFormError(null)
    setSubmitSuccess(null)

    const cleanName = reviewerName.trim()
    const cleanNote = reviewerNote.trim()
    if (cleanName.length < 2) {
      setFormError('Please enter a reviewer name (at least 2 characters).')
      return
    }
    if (cleanNote.length < 10) {
      setFormError('Please enter a meaningful reviewer note (at least 10 characters).')
      return
    }

    setSubmitting(true)
    try {
      const updated = await submitGovernanceDecision(selectedId, {
        decision,
        reviewer_name: cleanName,
        reviewer_note: cleanNote,
      })
      setDetail(updated)
      setReviewerNote('')
      setSubmitSuccess(
        `Saved human decision "${statusBadge(decision).label}" by ${cleanName}. Previous history was preserved and trust scores / monitors were not modified.`,
      )
      await loadWorkspace()
    } catch (err: unknown) {
      setFormError(
        err instanceof Error ? err.message : 'Unable to save governance decision.',
      )
    } finally {
      setSubmitting(false)
    }
  }

  const hasFilters = Boolean(statusFilter || severityFilter || assetFilter || reviewTab !== 'all')

  function handleResetFilters() {
    setReviewTab('all')
    setStatusFilter('')
    setSeverityFilter('')
    setAssetFilter('')
  }

  return (
    <>
      <section className="page-intro" aria-label="Governance introduction">
        <div className="page-intro-copy">
          <p className="page-intro-eyebrow">Human-in-the-Loop Stewardship · PostgreSQL 16</p>
          <h2 className="page-intro-title">Governance</h2>
          <p className="page-intro-subtitle">
            Review automated synthetic findings, record accountable human decisions with mandatory
            notes, and preserve an append-only review history without altering automated scores.
          </p>
        </div>
        <div className="page-intro-actions">
          <StatusBadge variant="checking" label="Synthetic Demo Data" />
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => void loadWorkspace()}
            disabled={listLoading}
          >
            <RefreshCw
              size={15}
              className={listLoading ? 'spin' : undefined}
              aria-hidden="true"
            />
            {listLoading ? 'Loading…' : 'Refresh Findings'}
          </button>
        </div>
      </section>

      <div className="data-notice rca-disclaimer-bar" role="note">
        <Info size={17} aria-hidden="true" />
        <div>
          <strong>Prototype disclosure:</strong>{' '}
          <span>
            All findings are <strong>automated synthetic suggestions</strong>. Reviewer names are{' '}
            <strong>manually entered</strong> (no authentication or RBAC is implemented). Human
            decisions are stored separately in PostgreSQL and{' '}
            <strong>do not modify trust scores, monitoring results, lineage, or RCA</strong>.
          </span>
        </div>
      </div>

      <section className="kpi-grid" aria-label="Governance review summary">
        <KpiCard
          label="Total Findings"
          value={summary ? String(summary.total_findings) : '—'}
          icon={<Scale size={18} />}
          statusLabel="Automated"
          statusVariant="neutral"
          sourceNote="Idempotent suggestions"
        />
        <KpiCard
          label="Pending Review"
          value={summary ? String(summary.pending_count) : '—'}
          icon={<Clock size={18} />}
          statusLabel="Awaiting Human"
          statusVariant="placeholder"
          sourceNote="No decision yet"
        />
        <KpiCard
          label="Completed Reviews"
          value={summary ? String(summary.completed_count) : '—'}
          icon={<ClipboardCheck size={18} />}
          statusLabel="Reviewed"
          statusVariant="success"
          sourceNote={
            summary
              ? `${summary.approved_count} approved · ${summary.rejected_count} rejected`
              : 'Human decision recorded'
          }
        />
        <KpiCard
          label="Needs Review"
          value={summary ? String(summary.needs_review_count) : '—'}
          icon={<AlertTriangle size={18} />}
          statusLabel="Follow-up"
          statusVariant="checking"
          sourceNote="Flagged for more evidence"
        />
      </section>

      <SectionCard
        title="Governance Review Queue"
        subtitle={
          listLoading
            ? 'Loading automated governance findings…'
            : `Showing ${findings.length} of ${summary?.total_findings ?? 0} findings`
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
        <div className="gov-tabs-row" role="tablist" aria-label="Review queue filter">
          {(
            [
              { id: 'all', label: `All (${summary?.total_findings ?? 0})` },
              { id: 'pending', label: `Pending (${summary?.pending_count ?? 0})` },
              { id: 'completed', label: `Completed (${summary?.completed_count ?? 0})` },
            ] as const
          ).map((tab) => (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={reviewTab === tab.id}
              className={`gov-tab-btn${reviewTab === tab.id ? ' active' : ''}`}
              onClick={() => setReviewTab(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <div className="discovery-toolbar">
          <label className="sr-only" htmlFor="gov-status-filter">
            Filter by status
          </label>
          <select
            id="gov-status-filter"
            className="discovery-select"
            value={statusFilter}
            onChange={(event) => setStatusFilter(event.target.value)}
          >
            <option value="">All statuses</option>
            <option value="pending">Pending</option>
            <option value="needs_review">Needs Review</option>
            <option value="approved">Approved</option>
            <option value="rejected">Rejected</option>
          </select>

          <label className="sr-only" htmlFor="gov-severity-filter">
            Filter by severity
          </label>
          <select
            id="gov-severity-filter"
            className="discovery-select"
            value={severityFilter}
            onChange={(event) => setSeverityFilter(event.target.value)}
          >
            <option value="">All severities</option>
            <option value="critical">Critical</option>
            <option value="warning">Warning</option>
            <option value="info">Info</option>
          </select>

          <label className="sr-only" htmlFor="gov-asset-filter">
            Filter by asset
          </label>
          <select
            id="gov-asset-filter"
            className="discovery-select"
            value={assetFilter}
            onChange={(event) => setAssetFilter(event.target.value)}
          >
            <option value="">All assets</option>
            {assetFacets.map((asset) => (
              <option key={asset.slug} value={asset.slug}>
                {asset.name}
              </option>
            ))}
          </select>
        </div>

        {listError ? (
          <EmptyState
            icon={<AlertCircle size={20} />}
            title="Could not load governance findings"
            description={`${listError}. Ensure FastAPI and PostgreSQL 16 are running locally.`}
            action={
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={() => void loadWorkspace()}
              >
                Retry Request
              </button>
            }
          />
        ) : listLoading ? (
          <div className="discovery-skeleton-list" aria-busy="true" aria-label="Loading findings">
            {[0, 1, 2].map((row) => (
              <div key={row} className="discovery-skeleton-row" style={{ height: 92 }} />
            ))}
          </div>
        ) : findings.length === 0 ? (
          <EmptyState
            icon={<Scale size={20} />}
            title={hasFilters ? 'No findings match these filters' : 'No governance findings'}
            description={
              hasFilters
                ? 'Switch tabs or clear status, severity, and asset filters.'
                : 'No automated findings were returned by /api/v1/governance/findings.'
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
            <div className="discovery-list-pane" role="listbox" aria-label="Governance findings">
              {findings.map((finding) => {
                const isSelected = finding.id === selectedId
                const st = statusBadge(finding.current_status)
                return (
                  <button
                    key={finding.id}
                    type="button"
                    role="option"
                    aria-selected={isSelected}
                    className={`discovery-asset-card gov-finding-card sev-${finding.severity}${isSelected ? ' selected' : ''}`}
                    onClick={() => setSelectedId(finding.id)}
                  >
                    <div className="obs-badge-group">
                      <span className="gov-auto-tag">Automated Suggestion</span>
                      <StatusBadge variant={severityBadge(finding.severity)} label={finding.severity} />
                    </div>
                    <strong className="gov-card-title">{finding.title}</strong>
                    <span className="obs-check-sub">
                      {finding.schema_name}.{finding.asset_name} · {formatCategory(finding.category)}
                    </span>
                    <div className="discovery-asset-meta">
                      <StatusBadge variant={st.variant} label={st.label} />
                      <span>
                        {finding.decision_count > 0
                          ? `${finding.decision_count} human review${finding.decision_count === 1 ? '' : 's'}`
                          : 'Unreviewed'}
                      </span>
                    </div>
                    {finding.latest_decision ? (
                      <div className="gov-card-latest-decision">
                        <UserCheck size={12} aria-hidden="true" />
                        <span>
                          {finding.latest_decision.reviewer_name} ·{' '}
                          {formatTimestamp(finding.latest_decision.decided_at)}
                        </span>
                      </div>
                    ) : null}
                  </button>
                )
              })}
            </div>

            <div className="discovery-detail-pane" aria-live="polite">
              {detailError ? (
                <EmptyState
                  icon={<AlertCircle size={20} />}
                  title="Could not load finding details"
                  description={detailError}
                  action={
                    selectedId !== null ? (
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => void loadDetail(selectedId)}
                      >
                        Retry Detail
                      </button>
                    ) : undefined
                  }
                />
              ) : detailLoading || !detail ? (
                <div className="discovery-detail-loading" aria-busy="true">
                  <div className="discovery-skeleton-row" />
                  <div className="discovery-skeleton-row" style={{ height: 180 }} />
                </div>
              ) : (
                <article className="discovery-detail-body">
                  <header className="discovery-detail-header">
                    <div>
                      <div className="obs-badge-group" style={{ marginBottom: 6 }}>
                        <span className="gov-auto-tag">Automated Suggestion</span>
                        <StatusBadge
                          variant={severityBadge(detail.severity)}
                          label={detail.severity}
                        />
                        <StatusBadge
                          variant={statusBadge(detail.current_status).variant}
                          label={`Current: ${statusBadge(detail.current_status).label}`}
                        />
                      </div>
                      <h3>{detail.title}</h3>
                      <span className="obs-check-sub">
                        {detail.schema_name}.{detail.asset_name} · {detail.domain} ·{' '}
                        {formatCategory(detail.category)}
                      </span>
                    </div>
                  </header>

                  <div className="discovery-descriptions-grid">
                    <section className="discovery-copy-box">
                      <h4>Automated Explanation</h4>
                      <p>{detail.explanation}</p>
                    </section>
                    <section className="discovery-copy-box">
                      <h4>Recommended Action</h4>
                      <p>{detail.suggested_action}</p>
                    </section>
                  </div>

                  <section className="discovery-subsection">
                    <div className="discovery-subsection-head">
                      <h4>Supporting Evidence Snapshot</h4>
                      <span>Read-only automated evidence</span>
                    </div>
                    <dl className="gov-evidence-grid">
                      {Object.entries(detail.evidence_snapshot).map(([key, value]) => (
                        <div key={key} className="gov-evidence-item">
                          <dt>{formatCategory(key)}</dt>
                          <dd>{formatEvidenceValue(value)}</dd>
                        </div>
                      ))}
                    </dl>
                  </section>

                  <div className="rca-quick-actions">
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => onOpenInDiscovery(detail.asset_slug)}
                    >
                      <Database size={13} aria-hidden="true" />
                      Discovery
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={onOpenLineage}
                    >
                      <GitBranch size={13} aria-hidden="true" />
                      Lineage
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
                      RCA
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={onOpenTrust}
                    >
                      <ShieldCheck size={13} aria-hidden="true" />
                      Trust Center
                    </button>
                  </div>

                  <section className="gov-review-form" aria-label="Submit human review decision">
                    <div className="gov-review-form-head">
                      <UserCheck size={16} aria-hidden="true" />
                      <div>
                        <h4>Record Human Review Decision</h4>
                        <p>
                          Manually entered reviewer name (no authentication). Submitting appends an
                          immutable history record without changing trust scores or monitoring.
                        </p>
                      </div>
                    </div>

                    <div className="gov-form-field">
                      <label htmlFor="gov-reviewer-name">Reviewer Name *</label>
                      <input
                        id="gov-reviewer-name"
                        type="text"
                        className="gov-input"
                        placeholder="e.g., Data Steward (manual prototype entry)"
                        value={reviewerName}
                        onChange={(event) => setReviewerName(event.target.value)}
                        maxLength={120}
                      />
                    </div>

                    <div className="gov-form-field">
                      <div className="gov-label-row">
                        <label htmlFor="gov-reviewer-note">Mandatory Reviewer Note *</label>
                        <span className="gov-char-count">
                          {reviewerNote.trim().length} / 10 min chars
                        </span>
                      </div>
                      <textarea
                        id="gov-reviewer-note"
                        className="gov-textarea"
                        rows={3}
                        placeholder="Document the evidence reviewed and rationale for your decision…"
                        value={reviewerNote}
                        onChange={(event) => setReviewerNote(event.target.value)}
                        maxLength={1500}
                      />
                    </div>

                    {formError ? (
                      <p className="health-error-note" role="alert">
                        {formError}
                      </p>
                    ) : null}
                    {submitSuccess ? (
                      <p className="gov-success-note" role="status">
                        {submitSuccess}
                      </p>
                    ) : null}

                    <div className="gov-decision-actions">
                      <button
                        type="button"
                        className="btn gov-btn-approve"
                        disabled={submitting}
                        onClick={() => void handleSubmitDecision('approved')}
                      >
                        <CheckCircle2 size={15} aria-hidden="true" />
                        Approve
                      </button>
                      <button
                        type="button"
                        className="btn gov-btn-reject"
                        disabled={submitting}
                        onClick={() => void handleSubmitDecision('rejected')}
                      >
                        <XCircle size={15} aria-hidden="true" />
                        Reject
                      </button>
                      <button
                        type="button"
                        className="btn gov-btn-review"
                        disabled={submitting}
                        onClick={() => void handleSubmitDecision('needs_review')}
                      >
                        <AlertTriangle size={15} aria-hidden="true" />
                        Needs Review
                      </button>
                    </div>
                  </section>

                  <section className="discovery-subsection">
                    <div className="discovery-subsection-head">
                      <h4>Finding Review History</h4>
                      <span>{detail.decisions.length} recorded decision(s)</span>
                    </div>
                    {detail.decisions.length > 0 ? (
                      <ol className="gov-history-list">
                        {detail.decisions.map((entry, idx) => {
                          const st = statusBadge(entry.decision)
                          return (
                            <li key={entry.id} className="gov-history-item">
                              <div className="discovery-lineage-top">
                                <div className="obs-badge-group">
                                  <StatusBadge variant={st.variant} label={st.label} />
                                  <span className="gov-human-tag">Human Decision</span>
                                  {idx === 0 ? (
                                    <span className="obs-signal-pill">Latest</span>
                                  ) : null}
                                </div>
                                <time className="activity-time">
                                  {formatTimestamp(entry.decided_at)}
                                </time>
                              </div>
                              <p className="gov-history-note">{entry.reviewer_note}</p>
                              <span className="obs-check-sub">Reviewer: {entry.reviewer_name}</span>
                            </li>
                          )
                        })}
                      </ol>
                    ) : (
                      <p className="discovery-lineage-empty">
                        No human decisions have been recorded for this finding yet.
                      </p>
                    )}
                  </section>
                </article>
              )}
            </div>
          </div>
        )}
      </SectionCard>

      <SectionCard
        title="Global Human Review Audit Log"
        subtitle="Append-only record of all persisted human decisions across governance findings."
        badge={<StatusBadge variant="neutral" label={`${historyItems.length} total`} />}
      >
        {historyItems.length > 0 ? (
          <div className="table-scroll">
            <table className="schema-table discovery-schema-table obs-history-table">
              <thead>
                <tr>
                  <th scope="col">Decided At</th>
                  <th scope="col">Asset</th>
                  <th scope="col">Finding</th>
                  <th scope="col">Decision</th>
                  <th scope="col">Reviewer</th>
                  <th scope="col">Note</th>
                </tr>
              </thead>
              <tbody>
                {historyItems.map((item) => {
                  const st = statusBadge(item.decision)
                  return (
                    <tr key={item.id}>
                      <td className="mono-cell">{formatTimestamp(item.decided_at)}</td>
                      <td className="mono-cell strong-cell">{item.asset_name}</td>
                      <td>{item.finding_title}</td>
                      <td>
                        <StatusBadge variant={st.variant} label={st.label} />
                      </td>
                      <td>{item.reviewer_name}</td>
                      <td>{item.reviewer_note}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState
            icon={<History size={20} />}
            title="No human decisions recorded yet"
            description="Submit an Approve, Reject, or Needs Review decision above to populate the persistent audit log."
          />
        )}
      </SectionCard>
    </>
  )
}
