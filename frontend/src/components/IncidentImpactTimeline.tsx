import { useCallback, useEffect, useState } from 'react'
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  GitBranch,
  HelpCircle,
  History,
  ShieldAlert,
  XCircle,
} from 'lucide-react'
import { getEnrichedRcaAnalysis, listIncidentOccurrences } from '../services/api'
import type { EnrichedRcaAnalysis, IncidentOccurrenceItem } from '../types/operations'
import { EmptyState } from './EmptyState'
import { SectionCard } from './SectionCard'
import { StatusBadge } from './StatusBadge'

interface IncidentHistoryPanelProps {
  dataVersion: number
  initialIncidentCode?: string | null
  onInspectImpactInLineage: (incidentCode: string) => void
}

function formatTs(iso: string | null): string {
  if (!iso) return '—'
  const parsed = new Date(iso)
  if (Number.isNaN(parsed.getTime())) return '—'
  return parsed.toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  })
}

export function IncidentHistoryPanel({
  dataVersion,
  initialIncidentCode = null,
  onInspectImpactInLineage,
}: IncidentHistoryPanelProps) {
  const [incidents, setIncidents] = useState<IncidentOccurrenceItem[]>([])
  const [selectedCode, setSelectedCode] = useState<string | null>(null)
  const [analysis, setAnalysis] = useState<EnrichedRcaAnalysis | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const loadList = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const resp = await listIncidentOccurrences()
      setIncidents(resp.items)
      setSelectedCode((curr) => {
        if (initialIncidentCode && resp.items.some((i) => i.incident_code === initialIncidentCode)) {
          return initialIncidentCode
        }
        if (curr && resp.items.some((i) => i.incident_code === curr)) return curr
        return resp.items[0]?.incident_code ?? null
      })
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Unable to load incident history.')
    } finally {
      setLoading(false)
    }
  }, [initialIncidentCode])

  useEffect(() => {
    void loadList()
  }, [loadList, dataVersion])

  useEffect(() => {
    if (!selectedCode) {
      setAnalysis(null)
      return
    }
    void getEnrichedRcaAnalysis(selectedCode)
      .then((res) => setAnalysis(res))
      .catch(() => setAnalysis(null))
  }, [selectedCode, dataVersion])

  return (
    <SectionCard
      title="Incident Occurrences, Reconciliation & Timeline"
      subtitle="Unique persisted incident occurrences (INC-XXXX) with supporting, contradicting, and missing evidence."
      badge={<StatusBadge variant="neutral" label={`${incidents.length} recorded`} />}
    >
      {error ? (
        <EmptyState
          icon={<AlertCircle size={18} />}
          title="Could not load incident history"
          description={error}
          action={
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => void loadList()}>
              Retry
            </button>
          }
        />
      ) : loading ? (
        <div className="discovery-skeleton-row" style={{ height: 110 }} aria-busy="true" />
      ) : incidents.length === 0 ? (
        <EmptyState
          icon={<History size={18} />}
          title="No persisted incidents yet"
          description="Trigger a simulated scenario from the simulator bar to record a new incident occurrence."
        />
      ) : (
        <div className="inc-history-layout">
          <div className="inc-history-list" role="listbox" aria-label="Persisted incidents">
            {incidents.map((inc) => {
              const selected = inc.incident_code === selectedCode
              return (
                <button
                  key={inc.incident_code}
                  type="button"
                  role="option"
                  aria-selected={selected}
                  className={`discovery-asset-card${selected ? ' selected' : ''}`}
                  onClick={() => setSelectedCode(inc.incident_code)}
                >
                  <div className="discovery-asset-top">
                    <div className="discovery-asset-titles">
                      <strong>{inc.incident_code}</strong>
                      <span>{inc.title}</span>
                    </div>
                    <StatusBadge
                      variant={inc.is_active ? 'error' : 'success'}
                      label={inc.status}
                    />
                  </div>
                  <div className="discovery-asset-meta">
                    <span>{inc.simulation_mode.replace(/_/g, ' ')}</span>
                    <span>{inc.batch_id}</span>
                  </div>
                </button>
              )
            })}
          </div>

          {analysis ? (
            <div className="inc-detail-box">
              <div className="discovery-detail-header">
                <div>
                  <div className="discovery-detail-eyebrow">
                    <code>{analysis.incident_code}</code>
                    <span>·</span>
                    <code>{analysis.batch_id}</code>
                    <span>·</span>
                    <span>{analysis.simulation_mode.replace(/_/g, ' ')}</span>
                  </div>
                  <h3 style={{ marginTop: 4 }}>{analysis.likely_hypothesis}</h3>
                </div>
                <div className="obs-badge-group">
                  <StatusBadge
                    variant={
                      analysis.plausibility_level === 'High'
                        ? 'error'
                        : analysis.plausibility_level === 'Medium'
                          ? 'checking'
                          : 'placeholder'
                    }
                    label={`${analysis.plausibility_level} Plausibility`}
                  />
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => onInspectImpactInLineage(analysis.incident_code)}
                  >
                    <GitBranch size={13} aria-hidden="true" />
                    Impact Lineage
                  </button>
                </div>
              </div>

              <div className="inc-evidence-cols">
                <div className="inc-ev-card support">
                  <h4>
                    <CheckCircle2 size={14} aria-hidden="true" /> Supporting Evidence
                  </h4>
                  {analysis.supporting_evidence.length > 0 ? (
                    <ul>
                      {analysis.supporting_evidence.map((e, i) => (
                        <li key={i}>{e}</li>
                      ))}
                    </ul>
                  ) : (
                    <p>None recorded.</p>
                  )}
                </div>
                <div className="inc-ev-card contradict">
                  <h4>
                    <XCircle size={14} aria-hidden="true" /> Contradicting Evidence
                  </h4>
                  {analysis.contradicting_evidence.length > 0 ? (
                    <ul>
                      {analysis.contradicting_evidence.map((e, i) => (
                        <li key={i}>{e}</li>
                      ))}
                    </ul>
                  ) : (
                    <p>No contradicting evidence observed.</p>
                  )}
                </div>
                <div className="inc-ev-card missing">
                  <h4>
                    <HelpCircle size={14} aria-hidden="true" /> Missing Evidence
                  </h4>
                  {analysis.missing_evidence.length > 0 ? (
                    <ul>
                      {analysis.missing_evidence.map((e, i) => (
                        <li key={i}>{e}</li>
                      ))}
                    </ul>
                  ) : (
                    <p>All configured evidence present.</p>
                  )}
                </div>
              </div>

              {analysis.reconciliation ? (
                <div className="trust-advisory-box">
                  <div className="trust-advisory-head">
                    <ShieldAlert size={14} aria-hidden="true" />
                    <strong>
                      Reconciliation Evidence: {analysis.reconciliation.diagnosis_label}
                    </strong>
                  </div>
                  <p>{analysis.reconciliation.explanation}</p>
                </div>
              ) : null}

              <div className="discovery-subsection">
                <div className="discovery-subsection-head">
                  <h4>Chronological Lifecycle Timeline</h4>
                  <span>{analysis.timeline.length} event(s)</span>
                </div>
                <ol className="gov-history-list">
                  {analysis.timeline.map((ev) => (
                    <li key={ev.id} className="inc-timeline-row">
                      <span className="obs-time">
                        <Clock size={12} aria-hidden="true" />
                        {formatTs(ev.occurred_at)}
                      </span>
                      <div>
                        <strong>{ev.title}</strong>
                        <p>{ev.detail}</p>
                      </div>
                    </li>
                  ))}
                </ol>
              </div>
            </div>
          ) : null}
        </div>
      )}
    </SectionCard>
  )
}
