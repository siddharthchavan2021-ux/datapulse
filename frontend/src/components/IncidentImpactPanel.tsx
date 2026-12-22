import { useCallback, useEffect, useState } from 'react'
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  GitBranch,
  HelpCircle,
  XCircle,
} from 'lucide-react'
import { getIncidentLineageImpact, listIncidentOccurrences } from '../services/api'
import type {
  IncidentLineageImpactNode,
  IncidentLineageImpactResponse,
  IncidentOccurrenceItem,
} from '../types/operations'
import { EmptyState } from './EmptyState'
import { SectionCard } from './SectionCard'
import { StatusBadge } from './StatusBadge'

interface IncidentImpactPanelProps {
  dataVersion: number
  initialIncidentCode?: string | null
  onOpenAssetInDiscovery: (slug: string) => void
}

function classMeta(impactClass: string) {
  switch (impactClass) {
    case 'origin_failure':
      return { color: 'red', label: 'Critical / Origin', Icon: XCircle }
    case 'confirmed_impact':
      return { color: 'red', label: 'Confirmed Impact', Icon: XCircle }
    case 'potential_impact':
      return { color: 'orange', label: 'Potential Impact', Icon: AlertTriangle }
    case 'warning_degraded':
      return { color: 'yellow', label: 'Warning / Degraded', Icon: AlertCircle }
    case 'healthy':
      return { color: 'green', label: 'Healthy', Icon: CheckCircle2 }
    default:
      return { color: 'grey', label: 'Unknown / Missing', Icon: HelpCircle }
  }
}

export function IncidentImpactPanel({
  dataVersion,
  initialIncidentCode = null,
  onOpenAssetInDiscovery,
}: IncidentImpactPanelProps) {
  const [incidents, setIncidents] = useState<IncidentOccurrenceItem[]>([])
  const [selectedCode, setSelectedCode] = useState<string>('')
  const [impact, setImpact] = useState<IncidentLineageImpactResponse | null>(null)
  const [impactedOnly, setImpactedOnly] = useState(false)
  const [loading, setLoading] = useState(false)

  const loadIncidents = useCallback(async () => {
    try {
      const resp = await listIncidentOccurrences()
      setIncidents(resp.items)
      setSelectedCode((curr) => {
        if (initialIncidentCode && resp.items.some((i) => i.incident_code === initialIncidentCode)) {
          return initialIncidentCode
        }
        if (curr && resp.items.some((i) => i.incident_code === curr)) return curr
        return resp.items[0]?.incident_code ?? ''
      })
    } catch {
      setIncidents([])
    }
  }, [initialIncidentCode])

  useEffect(() => {
    void loadIncidents()
  }, [loadIncidents, dataVersion])

  useEffect(() => {
    if (!selectedCode) {
      setImpact(null)
      return
    }
    setLoading(true)
    void getIncidentLineageImpact(selectedCode)
      .then((res) => setImpact(res))
      .catch(() => setImpact(null))
      .finally(() => setLoading(false))
  }, [selectedCode, dataVersion])

  const displayedNodes: IncidentLineageImpactNode[] = (impact?.nodes ?? []).filter((n) =>
    impactedOnly
      ? n.impact_class !== 'healthy' && n.impact_class !== 'unknown'
      : true,
  )

  return (
    <SectionCard
      title="Incident-Aware Impact Assessment"
      subtitle="Color + icon + label classification distinguishing confirmed failure from potential lineage impact and verified healthy assets."
      badge={
        impact ? (
          <StatusBadge variant="neutral" label={`${impact.incident_code} · ${impact.incident_status}`} />
        ) : undefined
      }
      actions={
        <div className="obs-badge-group">
          <label htmlFor="lin-inc-select" className="sr-only">
            Select incident for impact analysis
          </label>
          <select
            id="lin-inc-select"
            className="discovery-select"
            value={selectedCode}
            onChange={(e) => setSelectedCode(e.target.value)}
          >
            {incidents.length === 0 ? <option value="">No incidents</option> : null}
            {incidents.map((inc) => (
              <option key={inc.incident_code} value={inc.incident_code}>
                {inc.incident_code} ({inc.status})
              </option>
            ))}
          </select>
          <label className="impact-toggle">
            <input
              type="checkbox"
              checked={impactedOnly}
              onChange={(e) => setImpactedOnly(e.target.checked)}
            />
            Impacted only
          </label>
        </div>
      }
    >
      <div className="impact-legend-bar" aria-label="Accessible impact legend">
        <span className="impact-chip red"><XCircle size={12} /> Red: Critical / Confirmed</span>
        <span className="impact-chip orange"><AlertTriangle size={12} /> Orange: Potential Impact</span>
        <span className="impact-chip yellow"><AlertCircle size={12} /> Yellow: Warning</span>
        <span className="impact-chip green"><CheckCircle2 size={12} /> Green: Healthy</span>
        <span className="impact-chip grey"><HelpCircle size={12} /> Grey: Unknown</span>
      </div>

      {loading ? (
        <div className="discovery-skeleton-row" style={{ height: 110 }} aria-busy="true" />
      ) : !impact || displayedNodes.length === 0 ? (
        <EmptyState
          icon={<GitBranch size={18} />}
          title={impactedOnly ? 'No impacted assets for this incident' : 'No incident selected'}
          description={
            impactedOnly
              ? 'Uncheck "Impacted only" to view healthy independent assets.'
              : 'Select an incident occurrence to inspect asset-by-asset impact classification.'
          }
        />
      ) : (
        <>
          <div className="impact-nodes-grid">
            {displayedNodes.map((node) => {
              const meta = classMeta(node.impact_class)
              const IconComp = meta.Icon
              return (
                <article key={node.slug} className={`impact-node-card color-${meta.color}`}>
                  <div className="discovery-lineage-top">
                    <span className={`impact-chip ${meta.color}`}>
                      <IconComp size={12} aria-hidden="true" />
                      {meta.label}
                    </span>
                    <span className="mono-cell" style={{ fontSize: '0.68rem' }}>
                      {node.trust_score !== null ? `${node.trust_score}/100` : 'No score'}
                    </span>
                  </div>
                  <button
                    type="button"
                    className="obs-inline-link"
                    style={{ fontSize: '0.92rem' }}
                    onClick={() => onOpenAssetInDiscovery(node.slug)}
                  >
                    {node.name}
                  </button>
                  <p className="impact-reason">{node.impact_reason}</p>
                  <div className="impact-meta-row">
                    <span>
                      Vol:{' '}
                      {node.latest_record_count !== null
                        ? Math.round(node.latest_record_count).toLocaleString()
                        : '—'}
                    </span>
                    <span>Owner: {node.owner.split('·')[0].trim()}</span>
                  </div>
                </article>
              )
            })}
          </div>
          <p className="lg-loading-note" style={{ marginTop: 10 }}>
            <strong>Note:</strong> {impact.distinction_note}
          </p>
        </>
      )}
    </SectionCard>
  )
}
