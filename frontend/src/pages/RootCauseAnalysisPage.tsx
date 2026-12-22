import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Background,
  BackgroundVariant,
  BaseEdge,
  EdgeLabelRenderer,
  Handle,
  MarkerType,
  Position,
  ReactFlow,
  ReactFlowProvider,
  getBezierPath,
} from '@xyflow/react'
import type { Edge, EdgeProps, Node, NodeProps } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import {
  Activity,
  AlertCircle,
  CheckCircle2,
  Clock,
  Database,
  GitBranch,
  Info,
  RefreshCw,
  SearchCheck,
  ShieldAlert,
} from 'lucide-react'
import { EmptyState } from '../components/EmptyState'
import { IncidentHistoryPanel } from '../components/IncidentImpactTimeline'
import { SectionCard } from '../components/SectionCard'
import { StatusBadge } from '../components/StatusBadge'
import type { StatusBadgeVariant } from '../components/StatusBadge'
import { getRcaIncidentDetail, getRcaIncidents } from '../services/api'
import type {
  RcaImpactNode,
  RcaImpactRole,
  RcaIncidentDetailResponse,
  RcaIncidentSummary,
} from '../types/rca'
import {
  LINEAGE_NODE_HEIGHT,
  LINEAGE_NODE_WIDTH,
  computeLineageLayout,
} from '../utils/lineageLayout'

interface RootCauseAnalysisPageProps {
  onOpenInDiscovery: (slug: string) => void
  onOpenLineage: (incidentCode?: string) => void
  onOpenObservability: () => void
  initialIncidentCode?: string | null
  dataVersion?: number
}

type ImpactFlowNodeData = {
  node: RcaImpactNode
}

type ImpactFlowEdgeData = {
  relationshipType: string
  isOnImpactPath: boolean
  skipSpan: number
  bypassY: number
}

type ImpactFlowNode = Node<ImpactFlowNodeData, 'rcaImpactNode'>
type ImpactFlowEdge = Edge<ImpactFlowEdgeData, 'rcaImpactEdge'>

function formatTimestamp(iso: string | null): string {
  if (!iso) return '—'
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

function formatMetric(value: number, unit: string): string {
  if (unit === 'minutes') {
    return `${Number.isInteger(value) ? value : value.toFixed(1)} min`
  }
  return `${Math.round(value).toLocaleString()} rows`
}

function roleLabel(role: RcaImpactRole): string {
  switch (role) {
    case 'origin_candidate':
      return 'Plausible Origin'
    case 'observed_issue':
      return 'Observed Issue'
    case 'potentially_affected':
      return 'Potentially Affected'
    case 'checked_healthy_upstream':
      return 'Healthy Upstream'
  }
}

function confidenceVariant(label: string): StatusBadgeVariant {
  const lower = label.toLowerCase()
  if (lower.includes('incomplete') || lower.includes('low')) return 'placeholder'
  if (lower.includes('medium')) return 'checking'
  return 'error'
}

function RcaImpactGraphNode({ data }: NodeProps<ImpactFlowNode>) {
  const { node } = data
  return (
    <div
      className={`rca-flow-node role-${node.impact_role}`}
      style={{ width: LINEAGE_NODE_WIDTH, minHeight: LINEAGE_NODE_HEIGHT }}
    >
      <Handle type="target" position={Position.Left} className="lg-handle" isConnectable={false} />
      <div className="rca-flow-bar" aria-hidden="true" />
      <div className="lg-node-content">
        <div className="lg-node-top">
          <span className={`rca-role-chip role-${node.impact_role}`}>
            {roleLabel(node.impact_role)}
          </span>
          {node.hop_distance !== null && node.hop_distance > 0 ? (
            <span className="lg-type-label">Hop {node.hop_distance}</span>
          ) : (
            <span className="lg-type-label">{node.monitor_status}</span>
          )}
        </div>
        <strong className="lg-node-title" title={node.name}>
          {node.name}
        </strong>
        <span className="lg-node-schema">
          {node.schema_name}.{node.name}
        </span>
        <div className="lg-node-foot">
          <span className="lg-node-owner">{node.active_signal_summary}</span>
          <span className="lg-node-counts">{node.asset_type}</span>
        </div>
      </div>
      <Handle type="source" position={Position.Right} className="lg-handle" isConnectable={false} />
    </div>
  )
}

function buildSkipPath(
  sourceX: number,
  sourceY: number,
  targetX: number,
  targetY: number,
  bypassY: number,
) {
  const leadX = 30
  const r = 14
  const startTurnX = sourceX + leadX
  const endTurnX = targetX - leadX
  const path = [
    `M ${sourceX} ${sourceY}`,
    `L ${startTurnX - r} ${sourceY}`,
    `Q ${startTurnX} ${sourceY} ${startTurnX} ${sourceY + r}`,
    `L ${startTurnX} ${bypassY - r}`,
    `Q ${startTurnX} ${bypassY} ${startTurnX + r} ${bypassY}`,
    `L ${endTurnX - r} ${bypassY}`,
    `Q ${endTurnX} ${bypassY} ${endTurnX} ${bypassY - r}`,
    `L ${endTurnX} ${targetY + r}`,
    `Q ${endTurnX} ${targetY} ${endTurnX + r} ${targetY}`,
    `L ${targetX} ${targetY}`,
  ].join(' ')
  return { path, labelX: (startTurnX + endTurnX) / 2, labelY: bypassY }
}

function RcaImpactGraphEdge({
  id,
  sourceX,
  sourceY,
  targetX,
  targetY,
  sourcePosition,
  targetPosition,
  markerEnd,
  style,
  data,
}: EdgeProps<ImpactFlowEdge>) {
  const skipSpan = data?.skipSpan ?? 1
  const bypassY = data?.bypassY ?? Math.max(sourceY, targetY) + 56
  let edgePath = ''
  let labelX = 0
  let labelY = 0

  if (skipSpan > 1) {
    const routed = buildSkipPath(sourceX, sourceY, targetX, targetY, bypassY)
    edgePath = routed.path
    labelX = routed.labelX
    labelY = routed.labelY
  } else {
    const [bezier, bx, by] = getBezierPath({
      sourceX,
      sourceY,
      sourcePosition,
      targetX,
      targetY,
      targetPosition,
      curvature: 0.3,
    })
    edgePath = bezier
    labelX = bx
    labelY = by
  }

  return (
    <>
      <BaseEdge id={id} path={edgePath} markerEnd={markerEnd} style={style} />
      {data?.relationshipType ? (
        <EdgeLabelRenderer>
          <div
            className={`lg-edge-label${data.isOnImpactPath ? ' state-downstream' : ''}`}
            style={{
              position: 'absolute',
              transform: `translate(-50%, -50%) translate(${labelX}px, ${labelY}px)`,
              pointerEvents: 'none',
            }}
          >
            {data.relationshipType}
          </div>
        </EdgeLabelRenderer>
      ) : null}
    </>
  )
}

const RCA_NODE_TYPES = { rcaImpactNode: RcaImpactGraphNode }
const RCA_EDGE_TYPES = { rcaImpactEdge: RcaImpactGraphEdge }

function RcaWorkspaceContent({
  onOpenInDiscovery,
  onOpenLineage,
  onOpenObservability,
  initialIncidentCode = null,
  dataVersion = 0,
}: RootCauseAnalysisPageProps) {
  const [incidents, setIncidents] = useState<RcaIncidentSummary[]>([])
  const [selectedIncidentId, setSelectedIncidentId] = useState<string | null>(null)
  const [detail, setDetail] = useState<RcaIncidentDetailResponse | null>(null)

  const [listLoading, setListLoading] = useState(true)
  const [detailLoading, setDetailLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const loadIncidents = useCallback(async () => {
    setListLoading(true)
    setError(null)
    try {
      const response = await getRcaIncidents()
      setIncidents(response.incidents)
      setSelectedIncidentId((current) => {
        if (current && response.incidents.some((inc) => inc.incident_id === current)) {
          return current
        }
        return response.incidents[0]?.incident_id ?? null
      })
    } catch (err: unknown) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to load root cause investigations from FastAPI.',
      )
      setIncidents([])
      setSelectedIncidentId(null)
    } finally {
      setListLoading(false)
    }
  }, [])

  useEffect(() => {
    void loadIncidents()
  }, [loadIncidents, dataVersion])

  const loadDetail = useCallback(async (incidentId: string) => {
    setDetailLoading(true)
    setError(null)
    try {
      const response = await getRcaIncidentDetail(incidentId)
      setDetail(response)
    } catch (err: unknown) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to load root cause investigation details.',
      )
      setDetail(null)
    } finally {
      setDetailLoading(false)
    }
  }, [])

  useEffect(() => {
    if (!selectedIncidentId) {
      setDetail(null)
      return
    }
    void loadDetail(selectedIncidentId)
  }, [selectedIncidentId, loadDetail])

  const { impactFlowNodes, impactFlowEdges } = useMemo(() => {
    if (!detail) {
      return {
        impactFlowNodes: [] as ImpactFlowNode[],
        impactFlowEdges: [] as ImpactFlowEdge[],
      }
    }
    const { impact_nodes, impact_edges } = detail.impact
    const layout = computeLineageLayout(impact_nodes, impact_edges)

    const nodes: ImpactFlowNode[] = impact_nodes.map((node) => ({
      id: node.slug,
      type: 'rcaImpactNode',
      position: layout.positions.get(node.slug) ?? { x: 0, y: 0 },
      data: { node },
      draggable: false,
    }))

    let bypassIdx = 0
    const edges: ImpactFlowEdge[] = impact_edges.map((edge) => {
      const srcCol = layout.columnBySlug.get(edge.source_slug) ?? 0
      const tgtCol = layout.columnBySlug.get(edge.target_slug) ?? srcCol + 1
      const skipSpan = Math.max(1, tgtCol - srcCol)
      const bypassY = layout.maxBottomY + 52 + (skipSpan > 1 ? bypassIdx++ : 0) * 40
      const stroke = edge.is_on_impact_path ? '#A75D43' : '#54816A'
      return {
        id: `rca-edge-${edge.id}`,
        source: edge.source_slug,
        target: edge.target_slug,
        type: 'rcaImpactEdge',
        animated: edge.is_on_impact_path,
        markerEnd: { type: MarkerType.ArrowClosed, color: stroke, width: 17, height: 17 },
        style: {
          stroke,
          strokeWidth: edge.is_on_impact_path ? 2.4 : 1.6,
          strokeDasharray: edge.is_on_impact_path ? undefined : '5 4',
        },
        data: {
          relationshipType: edge.relationship_type,
          isOnImpactPath: edge.is_on_impact_path,
          skipSpan,
          bypassY,
        },
      }
    })

    return { impactFlowNodes: nodes, impactFlowEdges: edges }
  }, [detail])

  return (
    <>
      <section className="page-intro" aria-label="Root cause analysis introduction">
        <div className="page-intro-copy">
          <p className="page-intro-eyebrow">Incident Diagnostics · Evidence &amp; Lineage</p>
          <h2 className="page-intro-title">Root Cause Analysis</h2>
          <p className="page-intro-subtitle">
            Deterministic four-factor plausibility ranking derived from existing PostgreSQL
            monitoring observations and lineage dependencies.
          </p>
        </div>
        <div className="page-intro-actions">
          <StatusBadge variant="checking" label="Synthetic Demo Data" />
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => void loadIncidents()}
            disabled={listLoading}
          >
            <RefreshCw size={15} className={listLoading ? 'spin' : undefined} aria-hidden="true" />
            {listLoading ? 'Analyzing…' : 'Refresh Analysis'}
          </button>
        </div>
      </section>

      <div className="data-notice rca-disclaimer-bar" role="note">
        <ShieldAlert size={17} aria-hidden="true" />
        <div>
          <strong>Plausibility ranking, not proven causation:</strong>{' '}
          <span>
            Candidates are ranked deterministically using synthetic demo monitoring records and
            lineage topology. Lineage correlation does <strong>not</strong> prove root-cause
            responsibility — verify logs and pipeline runs before remediation.
          </span>
        </div>
      </div>

      <IncidentHistoryPanel
        dataVersion={dataVersion}
        initialIncidentCode={initialIncidentCode}
        onInspectImpactInLineage={(code) => onOpenLineage(code)}
      />

      {error ? (
        <SectionCard title="Analysis Unavailable">
          <EmptyState
            icon={<AlertCircle size={20} />}
            title="Could not load root cause investigations"
            description={`${error}. Ensure FastAPI and PostgreSQL 16 are running locally.`}
            action={
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={() => void loadIncidents()}
              >
                Retry Request
              </button>
            }
          />
        </SectionCard>
      ) : listLoading ? (
        <div className="discovery-skeleton-list" aria-busy="true" aria-label="Loading incidents">
          <div className="discovery-skeleton-row" style={{ height: 100 }} />
          <div className="discovery-skeleton-row" style={{ height: 220 }} />
        </div>
      ) : incidents.length === 0 ? (
        <SectionCard title="Active Investigations" badge={<StatusBadge variant="success" label="All Healthy" />}>
          <EmptyState
            icon={<CheckCircle2 size={20} />}
            title="No active investigations"
            description="All latest monitoring checks in PostgreSQL are healthy. No failed or warning signals require root cause investigation."
          />
        </SectionCard>
      ) : (
        <>
          <SectionCard
            title="Active Investigations"
            subtitle={`${incidents.length} open investigation${incidents.length === 1 ? '' : 's'} grouped dynamically from failed/warning signals and lineage.`}
            badge={<StatusBadge variant="neutral" label="/api/v1/rca/incidents" />}
          >
            <div className="rca-incident-list" role="listbox" aria-label="Active incidents">
              {incidents.map((inc) => {
                const selected = inc.incident_id === selectedIncidentId
                return (
                  <button
                    key={inc.incident_id}
                    type="button"
                    role="option"
                    aria-selected={selected}
                    className={`rca-incident-card${selected ? ' selected' : ''}`}
                    onClick={() => setSelectedIncidentId(inc.incident_id)}
                  >
                    <div className="rca-incident-top">
                      <div>
                        <span className="rca-incident-id">{inc.incident_id}</span>
                        <h3>{inc.title}</h3>
                      </div>
                      <div className="obs-badge-group">
                        <StatusBadge
                          variant={inc.severity === 'critical' ? 'error' : 'checking'}
                          label={inc.severity}
                        />
                        <StatusBadge variant="neutral" label={inc.status} />
                      </div>
                    </div>
                    <div className="rca-incident-meta">
                      <span>
                        <Clock size={12} aria-hidden="true" />
                        First detected {formatTimestamp(inc.detected_at)}
                      </span>
                      <span>{inc.affected_asset_count} affected assets</span>
                      <span>{inc.observed_signal_count} active signals</span>
                      <span>{inc.potentially_affected_count} potentially affected</span>
                      <span>
                        Top plausible origin: <strong>{inc.top_candidate_name}</strong> (
                        {inc.top_candidate_score}/100 · {inc.confidence_label})
                      </span>
                    </div>
                  </button>
                )
              })}
            </div>
          </SectionCard>

          {detailLoading || !detail ? (
            <div className="discovery-skeleton-row" style={{ height: 260 }} aria-busy="true" />
          ) : (
            <>
              <SectionCard
                title="Ranked Plausible Origins"
                subtitle={detail.methodology_note}
                badge={
                  <StatusBadge
                    variant={confidenceVariant(detail.incident.confidence_label)}
                    label={detail.incident.confidence_label}
                  />
                }
                actions={
                  <div className="rca-quick-actions">
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => onOpenInDiscovery(detail.incident.top_candidate_slug)}
                    >
                      <Database size={13} aria-hidden="true" />
                      Discovery
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => onOpenLineage(initialIncidentCode ?? undefined)}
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
                  </div>
                }
              >
                <div className="rca-candidates-stack">
                  {detail.candidates.map((cand) => (
                    <article
                      key={cand.asset_slug}
                      className={`rca-candidate-card${cand.rank === 1 ? ' rank-top' : ''}`}
                    >
                      <header className="rca-candidate-head">
                        <div className="rca-candidate-title-block">
                          <span className="rca-rank-pill">#{cand.rank}</span>
                          <div>
                            <div className="rca-candidate-name-row">
                              <h3>{cand.asset_name}</h3>
                              <StatusBadge
                                variant={confidenceVariant(cand.confidence_label)}
                                label={cand.confidence_label}
                              />
                              {!cand.evidence_complete ? (
                                <StatusBadge variant="placeholder" label="Incomplete Evidence" />
                              ) : null}
                            </div>
                            <span className="obs-check-sub">
                              {cand.schema_name}.{cand.asset_name} · {cand.owner} ·{' '}
                              {cand.source_system}
                            </span>
                          </div>
                        </div>

                        <div className="rca-score-box">
                          <span>Plausibility</span>
                          <strong>
                            {cand.plausibility_score}
                            <small> / {cand.max_score}</small>
                          </strong>
                        </div>
                      </header>

                      <p className="obs-explanation">{cand.rationale}</p>

                      <div className="rca-factors-grid">
                        {cand.score_breakdown.map((factor) => {
                          const pct =
                            factor.max_score > 0
                              ? Math.min(100, (factor.score / factor.max_score) * 100)
                              : 0
                          return (
                            <div key={factor.key} className="rca-factor-item">
                              <div className="rca-factor-top">
                                <strong>{factor.label}</strong>
                                <span>
                                  {factor.score} / {factor.max_score}
                                </span>
                              </div>
                              <div className="rca-factor-track" aria-hidden="true">
                                <div className="rca-factor-fill" style={{ width: `${pct}%` }} />
                              </div>
                              <p>{factor.explanation}</p>
                            </div>
                          )
                        })}
                      </div>

                      <footer className="rca-candidate-foot">
                        <Info size={13} aria-hidden="true" />
                        <span>{cand.uncertainty_note}</span>
                      </footer>
                    </article>
                  ))}
                </div>

                {detail.checked_healthy_upstreams.length > 0 ? (
                  <div className="rca-healthy-box">
                    <div className="rca-healthy-head">
                      <CheckCircle2 size={15} aria-hidden="true" />
                      <strong>Checked Healthy Upstream Assets (Supporting Evidence)</strong>
                    </div>
                    <p>
                      These upstream dependencies were evaluated and show no active warning or
                      failed signals, reducing their likelihood as plausible origins in this demo
                      scenario.
                    </p>
                    <div className="rca-healthy-grid">
                      {detail.checked_healthy_upstreams.map((up) => (
                        <div key={up.asset_slug} className="rca-healthy-item">
                          <div className="discovery-lineage-top">
                            <strong>{up.asset_name}</strong>
                            <StatusBadge variant="success" label="Healthy" />
                          </div>
                          <span className="obs-check-sub">
                            Connected to <code>{up.connected_to_slug}</code> via{' '}
                            <code>{up.relationship_type}</code>
                          </span>
                          <ul>
                            {up.latest_observations.map((obs) => (
                              <li key={obs.id}>
                                {obs.signal_type}:{' '}
                                <strong>{formatMetric(obs.observed_value, obs.expected_unit)}</strong>{' '}
                                (expected {formatMetric(obs.expected_value, obs.expected_unit)})
                              </li>
                            ))}
                          </ul>
                        </div>
                      ))}
                    </div>
                  </div>
                ) : null}
              </SectionCard>

              <SectionCard
                title="Downstream Impact & Dependency Paths"
                subtitle={`Tracing downstream lineage from plausible origin '${detail.impact.origin_candidate_slug}'. Distinguishes observed issues from currently healthy assets at risk.`}
                badge={<StatusBadge variant="neutral" label="@xyflow/react" />}
              >
                <div className="lg-legend" aria-label="Impact graph legend">
                  <span className="lg-legend-item">
                    <i className="lg-swatch consumer" /> Plausible Origin (Observed Failed)
                  </span>
                  <span className="lg-legend-item">
                    <i className="lg-swatch source" /> Observed Downstream Issue
                  </span>
                  <span className="lg-legend-item">
                    <i className="rca-swatch-dashed" /> Potentially Affected (Currently Healthy)
                  </span>
                  <span className="lg-legend-item">
                    <i className="lg-swatch transform" /> Checked Healthy Upstream
                  </span>
                </div>

                <div className="rca-impact-canvas" aria-label="Downstream impact lineage graph">
                  <ReactFlow
                    nodes={impactFlowNodes}
                    edges={impactFlowEdges}
                    nodeTypes={RCA_NODE_TYPES}
                    edgeTypes={RCA_EDGE_TYPES}
                    fitView
                    fitViewOptions={{ padding: 0.2 }}
                    minZoom={0.4}
                    maxZoom={1.5}
                    nodesDraggable={false}
                    nodesConnectable={false}
                    proOptions={{ hideAttribution: true }}
                  >
                    <Background
                      variant={BackgroundVariant.Dots}
                      gap={20}
                      size={1.2}
                      color="#DCD3C8"
                    />
                  </ReactFlow>
                </div>

                <div className="rca-paths-section">
                  <h4>Complete Dependency Paths</h4>
                  {detail.impact.dependency_paths.length > 0 ? (
                    <ul className="rca-paths-list">
                      {detail.impact.dependency_paths.map((path) => (
                        <li key={`${path.from_slug}-${path.to_slug}-${path.hop_count}`} className="rca-path-row">
                          <span className="rca-path-text">{path.summary}</span>
                          <div className="obs-badge-group">
                            <span className="obs-signal-pill">
                              {path.hop_count} {path.hop_count === 1 ? 'hop' : 'hops'}
                            </span>
                            <StatusBadge
                              variant={
                                path.impact_classification === 'observed_issue'
                                  ? 'checking'
                                  : 'success'
                              }
                              label={
                                path.impact_classification === 'observed_issue'
                                  ? 'Observed Issue'
                                  : 'Potentially Affected (Healthy)'
                              }
                            />
                          </div>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="discovery-lineage-empty">
                      No downstream assets are linked to {detail.impact.origin_candidate_slug}.
                    </p>
                  )}
                </div>
              </SectionCard>

              <SectionCard
                title="Chronological Monitoring Evidence"
                subtitle="All warning and failed synthetic monitoring observations contributing to onset timing and plausibility scores."
                badge={
                  <StatusBadge
                    variant="checking"
                    label={`${detail.evidence.length} observations`}
                  />
                }
              >
                {detail.evidence.length > 0 ? (
                  <div className="table-scroll">
                    <table className="schema-table discovery-schema-table obs-history-table">
                      <thead>
                        <tr>
                          <th scope="col">Detected At</th>
                          <th scope="col">Asset</th>
                          <th scope="col">Signal</th>
                          <th scope="col">Status</th>
                          <th scope="col">Expected</th>
                          <th scope="col">Observed</th>
                          <th scope="col">Deviation</th>
                          <th scope="col">Explanation</th>
                        </tr>
                      </thead>
                      <tbody>
                        {detail.evidence.map((obs) => (
                          <tr key={obs.id}>
                            <td className="mono-cell">{formatTimestamp(obs.detected_at)}</td>
                            <td className="mono-cell strong-cell">{obs.asset_name}</td>
                            <td>{obs.signal_type}</td>
                            <td>
                              <StatusBadge
                                variant={obs.status === 'failed' ? 'error' : 'checking'}
                                label={obs.status}
                              />
                            </td>
                            <td className="mono-cell">
                              {formatMetric(obs.expected_value, obs.expected_unit)}
                            </td>
                            <td className="mono-cell">
                              {formatMetric(obs.observed_value, obs.expected_unit)}
                            </td>
                            <td className="mono-cell">
                              {obs.deviation_pct !== null
                                ? `${obs.deviation_pct > 0 ? '+' : ''}${obs.deviation_pct.toFixed(1)}%`
                                : 'Missing'}
                            </td>
                            <td>
                              {obs.explanation}
                              {obs.is_injected_issue ? (
                                <>
                                  {' '}
                                  <span className="obs-injected-pill">Injected</span>
                                </>
                              ) : null}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <EmptyState
                    icon={<SearchCheck size={20} />}
                    title="No abnormal monitoring evidence"
                    description="No warning or failed observations were found for this investigation."
                  />
                )}
              </SectionCard>
            </>
          )}
        </>
      )}
    </>
  )
}

export function RootCauseAnalysisPage(props: RootCauseAnalysisPageProps) {
  return (
    <ReactFlowProvider>
      <RcaWorkspaceContent {...props} />
    </ReactFlowProvider>
  )
}
