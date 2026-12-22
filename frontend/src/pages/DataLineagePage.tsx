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
  useReactFlow,
} from '@xyflow/react'
import type { Edge, EdgeProps, Node, NodeProps } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import {
  AlertCircle,
  ArrowDownRight,
  ArrowRight,
  ArrowUpLeft,
  Clock,
  Database,
  ExternalLink,
  GitBranch,
  Info,
  Maximize2,
  RefreshCw,
  RotateCcw,
  Search,
  Server,
  UserCheck,
  ZoomIn,
  ZoomOut,
} from 'lucide-react'
import { EmptyState } from '../components/EmptyState'
import { IncidentImpactPanel } from '../components/IncidentImpactPanel'
import { SectionCard } from '../components/SectionCard'
import { StatusBadge } from '../components/StatusBadge'
import { getAssetLineage, getLineageGraph } from '../services/api'
import type {
  AssetLineageDetailResponse,
  LineageEdgeData,
  LineageGraphResponse,
  LineageNodeData,
  LineageStage,
} from '../types/lineage'
import {
  LINEAGE_NODE_HEIGHT,
  LINEAGE_NODE_WIDTH,
  computeLineageLayout,
} from '../utils/lineageLayout'
import '../lineage-modern.css'

type NodeVisualState = 'default' | 'selected' | 'upstream' | 'downstream' | 'dimmed'
type EdgeVisualState = 'default' | 'upstream' | 'downstream' | 'dimmed'

type FlowNodeData = {
  asset: LineageNodeData
  visualState: NodeVisualState
  matchesFilter: boolean
}

type FlowEdgeData = {
  edge: LineageEdgeData
  visualState: EdgeVisualState
  skipSpan: number
  bypassY: number
  bypassIndex: number
}

type LineageFlowNode = Node<FlowNodeData, 'lineageAsset'>
type LineageFlowEdge = Edge<FlowEdgeData, 'lineageRelation'>

function formatStageLabel(stage: LineageStage): string {
  switch (stage) {
    case 'source':
      return 'Source'
    case 'transformation':
      return 'Transform'
    case 'consumer':
      return 'Consumer'
    case 'standalone':
      return 'Standalone'
  }
}

function formatTypeLabel(value: string): string {
  if (!value) return 'Asset'
  return value.charAt(0).toUpperCase() + value.slice(1)
}

function LineageAssetNode({ data }: NodeProps<LineageFlowNode>) {
  const { asset, visualState, matchesFilter } = data
  const badgeText =
    visualState === 'selected'
      ? 'Selected'
      : visualState === 'upstream'
        ? 'Upstream'
        : visualState === 'downstream'
          ? 'Downstream'
          : formatStageLabel(asset.stage)

  return (
    <div
      className={`lg-node stage-${asset.stage} state-${visualState}${matchesFilter ? '' : ' filtered-out'}`}
      style={{ width: LINEAGE_NODE_WIDTH, minHeight: LINEAGE_NODE_HEIGHT }}
    >
      <Handle
        type="target"
        position={Position.Left}
        className="lg-handle"
        isConnectable={false}
      />

      <div className="lg-node-bar" aria-hidden="true" />
      <div className="lg-node-content">
        <div className="lg-node-top">
          <span className={`lg-stage-chip stage-${asset.stage} state-${visualState}`}>
            {badgeText}
          </span>
          <span className="lg-type-label">{formatTypeLabel(asset.asset_type)}</span>
        </div>

        <strong className="lg-node-title" title={asset.name}>
          {asset.name}
        </strong>
        <span className="lg-node-schema" title={`${asset.schema_name}.${asset.name}`}>
          {asset.schema_name}.{asset.name}
        </span>

        <div className="lg-node-foot">
          <span className="lg-node-owner" title={asset.owner}>
            {asset.owner.split('·')[0].trim()}
          </span>
          <span className="lg-node-counts" aria-label="Upstream and downstream counts">
            ↑{asset.upstream_count} · ↓{asset.downstream_count}
          </span>
        </div>
      </div>

      <Handle
        type="source"
        position={Position.Right}
        className="lg-handle"
        isConnectable={false}
      />
    </div>
  )
}

function buildSkipPath(
  sourceX: number,
  sourceY: number,
  targetX: number,
  targetY: number,
  bypassY: number,
): { path: string; labelX: number; labelY: number } {
  const leadX = 32
  const r = 14
  const startTurnX = sourceX + leadX
  const endTurnX = targetX - leadX
  const yDown = bypassY

  const path = [
    `M ${sourceX} ${sourceY}`,
    `L ${startTurnX - r} ${sourceY}`,
    `Q ${startTurnX} ${sourceY} ${startTurnX} ${sourceY + r}`,
    `L ${startTurnX} ${yDown - r}`,
    `Q ${startTurnX} ${yDown} ${startTurnX + r} ${yDown}`,
    `L ${endTurnX - r} ${yDown}`,
    `Q ${endTurnX} ${yDown} ${endTurnX} ${yDown - r}`,
    `L ${endTurnX} ${targetY + r}`,
    `Q ${endTurnX} ${targetY} ${endTurnX + r} ${targetY}`,
    `L ${targetX} ${targetY}`,
  ].join(' ')

  return {
    path,
    labelX: (startTurnX + endTurnX) / 2,
    labelY: yDown,
  }
}

function LineageRelationEdge({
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
}: EdgeProps<LineageFlowEdge>) {
  const skipSpan = data?.skipSpan ?? 1
  const bypassY = data?.bypassY ?? Math.max(sourceY, targetY) + 60
  const relationshipType = data?.edge.relationship_type ?? ''
  const visualState = data?.visualState ?? 'default'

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
      curvature: 0.32,
    })
    edgePath = bezier
    labelX = bx
    labelY = by
  }

  return (
    <>
      <BaseEdge id={id} path={edgePath} markerEnd={markerEnd} style={style} />
      {relationshipType ? (
        <EdgeLabelRenderer>
          <div
            className={`lg-edge-label state-${visualState}`}
            style={{
              position: 'absolute',
              transform: `translate(-50%, -50%) translate(${labelX}px, ${labelY}px)`,
              pointerEvents: 'none',
            }}
            title={data?.edge.description}
          >
            {relationshipType}
          </div>
        </EdgeLabelRenderer>
      ) : null}
    </>
  )
}

const NODE_TYPES = { lineageAsset: LineageAssetNode }
const EDGE_TYPES = { lineageRelation: LineageRelationEdge }

function getEdgeStroke(state: EdgeVisualState): string {
  if (state === 'upstream') return '#2E6B4E'
  if (state === 'downstream') return '#9E3E26'
  if (state === 'dimmed') return '#EAECEF'
  return '#A8C5DA'
}

interface DataLineagePageProps {
  onOpenInDiscovery: (slug: string) => void
  initialIncidentCode?: string | null
  dataVersion?: number
}

function DataLineageCanvasView({
  onOpenInDiscovery,
  initialIncidentCode = null,
  dataVersion = 0,
}: DataLineagePageProps) {
  const reactFlow = useReactFlow()
  const [graph, setGraph] = useState<LineageGraphResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const [searchQuery, setSearchQuery] = useState('')
  const [typeFilter, setTypeFilter] = useState('')

  const [selectedSlug, setSelectedSlug] = useState<string | null>(null)
  const [detail, setDetail] = useState<AssetLineageDetailResponse | null>(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [detailError, setDetailError] = useState<string | null>(null)

  const loadGraph = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const response = await getLineageGraph()
      setGraph(response)
      setSelectedSlug((current) =>
        current && response.nodes.some((node) => node.slug === current) ? current : null,
      )
    } catch (err: unknown) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to load the lineage graph from the FastAPI backend.',
      )
      setGraph(null)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void loadGraph()
  }, [loadGraph, dataVersion])

  const loadNodeDetail = useCallback(async (slug: string) => {
    setDetailLoading(true)
    setDetailError(null)
    try {
      const response = await getAssetLineage(slug)
      setDetail(response)
    } catch (err: unknown) {
      setDetailError(
        err instanceof Error
          ? err.message
          : 'Unable to load upstream and downstream dependencies for this asset.',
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
    void loadNodeDetail(selectedSlug)
  }, [selectedSlug, loadNodeDetail])

  // Compute dependency sets from the backend detail payload for active highlighting
  const highlightSets = useMemo(() => {
    const upstreamSlugs = new Set<string>()
    const downstreamSlugs = new Set<string>()
    const upstreamEdgeIds = new Set<number>()
    const downstreamEdgeIds = new Set<number>()

    if (selectedSlug && detail && detail.node.slug === selectedSlug) {
      for (const n of detail.upstream_nodes) upstreamSlugs.add(n.slug)
      for (const n of detail.downstream_nodes) downstreamSlugs.add(n.slug)

      const upstreamAndSelf = new Set<string>([...upstreamSlugs, selectedSlug])
      const downstreamAndSelf = new Set<string>([...downstreamSlugs, selectedSlug])

      for (const edge of detail.edges) {
        if (upstreamSlugs.has(edge.source_slug) && upstreamAndSelf.has(edge.target_slug)) {
          upstreamEdgeIds.add(edge.id)
        } else if (
          downstreamAndSelf.has(edge.source_slug) &&
          downstreamSlugs.has(edge.target_slug)
        ) {
          downstreamEdgeIds.add(edge.id)
        }
      }
    }

    return { upstreamSlugs, downstreamSlugs, upstreamEdgeIds, downstreamEdgeIds }
  }, [selectedSlug, detail])

  const { flowNodes, flowEdges } = useMemo(() => {
    if (!graph || graph.nodes.length === 0) {
      return { flowNodes: [] as LineageFlowNode[], flowEdges: [] as LineageFlowEdge[] }
    }

    const layout = computeLineageLayout(graph.nodes, graph.edges)
    const normalizedSearch = searchQuery.trim().toLowerCase()
    const hasFilter = Boolean(normalizedSearch || typeFilter)

    const matchSet = new Set<string>()
    for (const node of graph.nodes) {
      const typeOk = !typeFilter || node.asset_type === typeFilter
      const searchOk =
        !normalizedSearch ||
        node.name.toLowerCase().includes(normalizedSearch) ||
        node.schema_name.toLowerCase().includes(normalizedSearch) ||
        node.domain.toLowerCase().includes(normalizedSearch) ||
        node.owner.toLowerCase().includes(normalizedSearch) ||
        node.source_system.toLowerCase().includes(normalizedSearch)
      if (typeOk && searchOk) matchSet.add(node.slug)
    }

    const nodes: LineageFlowNode[] = graph.nodes.map((asset) => {
      const pos = layout.positions.get(asset.slug) ?? { x: 0, y: 0 }
      const matchesFilter = matchSet.has(asset.slug)
      let visualState: NodeVisualState = 'default'

      if (selectedSlug) {
        if (asset.slug === selectedSlug) {
          visualState = 'selected'
        } else if (highlightSets.upstreamSlugs.has(asset.slug)) {
          visualState = 'upstream'
        } else if (highlightSets.downstreamSlugs.has(asset.slug)) {
          visualState = 'downstream'
        } else {
          visualState = 'dimmed'
        }
      } else if (hasFilter && !matchesFilter) {
        visualState = 'dimmed'
      }

      return {
        id: asset.slug,
        type: 'lineageAsset',
        position: pos,
        data: { asset, visualState, matchesFilter },
        draggable: false,
      }
    })

    let bypassLane = 0
    const edges: LineageFlowEdge[] = graph.edges.map((edge) => {
      const srcCol = layout.columnBySlug.get(edge.source_slug) ?? 0
      const tgtCol = layout.columnBySlug.get(edge.target_slug) ?? srcCol + 1
      const skipSpan = Math.max(1, tgtCol - srcCol)
      const currentBypassIndex = skipSpan > 1 ? bypassLane++ : 0
      const bypassY = layout.maxBottomY + 54 + currentBypassIndex * 42

      let visualState: EdgeVisualState = 'default'
      if (selectedSlug) {
        if (highlightSets.upstreamEdgeIds.has(edge.id)) {
          visualState = 'upstream'
        } else if (highlightSets.downstreamEdgeIds.has(edge.id)) {
          visualState = 'downstream'
        } else {
          visualState = 'dimmed'
        }
      } else if (hasFilter) {
        if (!matchSet.has(edge.source_slug) && !matchSet.has(edge.target_slug)) {
          visualState = 'dimmed'
        }
      }

      const stroke = getEdgeStroke(visualState)
      return {
        id: `edge-${edge.id}`,
        source: edge.source_slug,
        target: edge.target_slug,
        type: 'lineageRelation',
        animated: visualState === 'upstream' || visualState === 'downstream',
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: stroke,
          width: 18,
          height: 18,
        },
        style: {
          stroke,
          strokeWidth: visualState === 'default' ? 1.7 : visualState === 'dimmed' ? 1.3 : 2.5,
          opacity: visualState === 'dimmed' ? 0.35 : 1,
        },
        data: {
          edge,
          visualState,
          skipSpan,
          bypassY,
          bypassIndex: currentBypassIndex,
        },
      }
    })

    return { flowNodes: nodes, flowEdges: edges }
  }, [graph, searchQuery, typeFilter, selectedSlug, highlightSets])

  const selectedNodeFallback = useMemo(() => {
    if (!selectedSlug || !graph) return null
    return graph.nodes.find((node) => node.slug === selectedSlug) ?? null
  }, [selectedSlug, graph])

  const activeNode = detail?.node.slug === selectedSlug ? detail.node : selectedNodeFallback

  const handleFitView = useCallback(() => {
    void reactFlow.fitView({ padding: 0.22, duration: 280 })
  }, [reactFlow])

  const handleReset = useCallback(() => {
    setSearchQuery('')
    setTypeFilter('')
    setSelectedSlug(null)
    void reactFlow.fitView({ padding: 0.22, duration: 280 })
  }, [reactFlow])

  const hasFilters = Boolean(searchQuery.trim() || typeFilter || selectedSlug)

  const directEdges = useMemo(() => {
    if (!graph || !selectedSlug) return []
    return graph.edges.filter(
      (edge) => edge.source_slug === selectedSlug || edge.target_slug === selectedSlug,
    )
  }, [graph, selectedSlug])

  return (
    <div className="dl-modern-theme">
      <section className="page-intro" aria-label="Data lineage introduction">
        <div className="page-intro-copy">
          <p className="page-intro-eyebrow">Dependency Graph · PostgreSQL 16</p>
          <h2 className="page-intro-title">Data Lineage</h2>
          <p className="page-intro-subtitle">
            Explore upstream sources, transformations, and downstream consumers loaded directly from
            PostgreSQL. Click any node to trace its full dependency chain.
          </p>
        </div>
        <div className="page-intro-actions">
          <StatusBadge variant="checking" label="Synthetic Demo Metadata" />
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => void loadGraph()}
            disabled={loading}
          >
            <RefreshCw size={15} className={loading ? 'spin' : undefined} aria-hidden="true" />
            {loading ? 'Loading…' : 'Refresh Graph'}
          </button>
        </div>
      </section>

      <div className="data-notice" role="note">
        <Info size={16} aria-hidden="true" />
        <div>
          <strong>Synthetic demo lineage:</strong>{' '}
          <span>
            Nodes and directed edges are read live from PostgreSQL 16 via{' '}
            <code>/api/v1/lineage</code> and represent fictional PS02 demo relationships — not
            live production pipeline telemetry.
          </span>
        </div>
      </div>

      <IncidentImpactPanel
        dataVersion={dataVersion}
        initialIncidentCode={initialIncidentCode}
        onOpenAssetInDiscovery={onOpenInDiscovery}
      />

      <SectionCard
        title="Interactive Dependency Graph"
        subtitle={
          loading
            ? 'Loading nodes and directed relationships…'
            : graph
              ? `${graph.total_nodes} assets · ${graph.total_edges} directed relationships`
              : 'Waiting for backend lineage graph'
        }
        badge={<StatusBadge variant="success" label="API Connected" />}
        actions={
          hasFilters ? (
            <button type="button" className="btn btn-secondary btn-sm" onClick={handleReset}>
              Reset View
            </button>
          ) : undefined
        }
      >
        <div className="lineage-controls-bar">
          <div className="discovery-search">
            <Search size={15} className="search-icon" aria-hidden="true" />
            <label htmlFor="lineage-search-input" className="sr-only">
              Search lineage assets
            </label>
            <input
              id="lineage-search-input"
              type="search"
              className="search-input"
              placeholder="Highlight asset by name, schema, owner, or source…"
              value={searchQuery}
              onChange={(event) => {
                setSearchQuery(event.target.value)
                if (selectedSlug && event.target.value.trim()) setSelectedSlug(null)
              }}
            />
          </div>

          <label htmlFor="lineage-type-filter" className="sr-only">
            Filter by asset type
          </label>
          <select
            id="lineage-type-filter"
            className="discovery-select"
            value={typeFilter}
            onChange={(event) => {
              setTypeFilter(event.target.value)
              if (selectedSlug && event.target.value) setSelectedSlug(null)
            }}
          >
            <option value="">All asset types</option>
            {(graph?.asset_types ?? []).map((type) => (
              <option key={type} value={type}>
                {formatTypeLabel(type)}
              </option>
            ))}
          </select>

          <div className="lg-canvas-actions" role="group" aria-label="Graph viewport controls">
            <button
              type="button"
              className="lg-ctrl-btn"
              onClick={() => void reactFlow.zoomIn({ duration: 200 })}
              title="Zoom in"
              aria-label="Zoom in"
            >
              <ZoomIn size={15} />
            </button>
            <button
              type="button"
              className="lg-ctrl-btn"
              onClick={() => void reactFlow.zoomOut({ duration: 200 })}
              title="Zoom out"
              aria-label="Zoom out"
            >
              <ZoomOut size={15} />
            </button>
            <button
              type="button"
              className="lg-ctrl-btn"
              onClick={handleFitView}
              title="Fit to screen"
              aria-label="Fit graph to screen"
            >
              <Maximize2 size={15} />
            </button>
            <button
              type="button"
              className="lg-ctrl-btn"
              onClick={handleReset}
              title="Reset view and filters"
              aria-label="Reset view and filters"
            >
              <RotateCcw size={15} />
            </button>
          </div>
        </div>

        <div className="lg-legend" aria-label="Graph legend">
          <span className="lg-legend-item">
            <i className="lg-swatch source" /> Source
          </span>
          <span className="lg-legend-item">
            <i className="lg-swatch transform" /> Transformation
          </span>
          <span className="lg-legend-item">
            <i className="lg-swatch consumer" /> Consumer
          </span>
          <span className="lg-legend-sep" aria-hidden="true">|</span>
          <span className="lg-legend-item">
            <i className="lg-line upstream" /> Upstream path
          </span>
          <span className="lg-legend-item">
            <i className="lg-line downstream" /> Downstream path
          </span>
        </div>

        {error ? (
          <EmptyState
            icon={<AlertCircle size={20} />}
            title="Could not load lineage graph"
            description={`${error}. Ensure FastAPI and PostgreSQL 16 are running locally.`}
            action={
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={() => void loadGraph()}
              >
                Retry Request
              </button>
            }
          />
        ) : loading ? (
          <div className="lg-skeleton-canvas" aria-busy="true" aria-label="Loading lineage graph">
            <div className="discovery-skeleton-row" style={{ height: 340 }} />
          </div>
        ) : !graph || graph.nodes.length === 0 ? (
          <EmptyState
            icon={<GitBranch size={20} />}
            title="No lineage assets available"
            description="No assets or relationships were returned by /api/v1/lineage."
          />
        ) : (
          <div className="lg-workspace">
            <div className="lg-canvas-shell" aria-label="Interactive lineage DAG canvas">
              <ReactFlow
                nodes={flowNodes}
                edges={flowEdges}
                nodeTypes={NODE_TYPES}
                edgeTypes={EDGE_TYPES}
                fitView
                fitViewOptions={{ padding: 0.22 }}
                minZoom={0.35}
                maxZoom={1.75}
                nodesDraggable={false}
                nodesConnectable={false}
                elementsSelectable
                onNodeClick={(_event, node) => {
                  setSelectedSlug((prev) => (prev === node.id ? null : node.id))
                }}
                onPaneClick={() => setSelectedSlug(null)}
                proOptions={{ hideAttribution: true }}
              >
                <Background
                  variant={BackgroundVariant.Dots}
                  gap={16}
                  size={1.2}
                  color="#D5DAE2"
                />
              </ReactFlow>
            </div>

            <aside className="lg-detail-panel" aria-live="polite" aria-label="Selected asset details">
              {!selectedSlug ? (
                <EmptyState
                  icon={<Database size={20} />}
                  title="Select an asset node"
                  description="Click any node in the graph to inspect its metadata, highlight upstream and downstream dependency paths, or jump into Data Discovery."
                />
              ) : detailError ? (
                <EmptyState
                  icon={<AlertCircle size={20} />}
                  title="Could not load dependencies"
                  description={detailError}
                  action={
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => void loadNodeDetail(selectedSlug)}
                    >
                      Retry Detail
                    </button>
                  }
                />
              ) : !activeNode ? (
                <div className="discovery-skeleton-row" style={{ height: 180 }} />
              ) : (
                <div className="lg-detail-body">
                  <header className="lg-detail-header">
                    <div>
                      <span className="lg-detail-schema">
                        {activeNode.schema_name}.{activeNode.name}
                      </span>
                      <h3>{activeNode.name}</h3>
                    </div>
                    <div className="discovery-detail-badges">
                      <StatusBadge variant="neutral" label={formatTypeLabel(activeNode.asset_type)} />
                      {activeNode.is_synthetic ? (
                        <StatusBadge variant="checking" label="Synthetic" />
                      ) : null}
                    </div>
                  </header>

                  <div className="lg-stat-pair">
                    <div className="lg-stat-box upstream">
                      <span>Upstream</span>
                      <strong>
                        {detail && detail.node.slug === activeNode.slug
                          ? detail.total_upstream
                          : activeNode.upstream_count}
                      </strong>
                      <small>{activeNode.upstream_count} direct</small>
                    </div>
                    <div className="lg-stat-box downstream">
                      <span>Downstream</span>
                      <strong>
                        {detail && detail.node.slug === activeNode.slug
                          ? detail.total_downstream
                          : activeNode.downstream_count}
                      </strong>
                      <small>{activeNode.downstream_count} direct</small>
                    </div>
                  </div>

                  <div className="lg-detail-meta">
                    <div className="discovery-meta-card">
                      <UserCheck size={15} aria-hidden="true" />
                      <div>
                        <span>Owner</span>
                        <strong>{activeNode.owner}</strong>
                      </div>
                    </div>
                    <div className="discovery-meta-card">
                      <Server size={15} aria-hidden="true" />
                      <div>
                        <span>Source System</span>
                        <strong>{activeNode.source_system}</strong>
                      </div>
                    </div>
                    <div className="discovery-meta-card">
                      <Clock size={15} aria-hidden="true" />
                      <div>
                        <span>Update Frequency</span>
                        <strong>{activeNode.update_frequency}</strong>
                      </div>
                    </div>
                  </div>

                  {detailLoading ? (
                    <p className="lg-loading-note">Refreshing dependency chain…</p>
                  ) : detail && detail.node.slug === activeNode.slug ? (
                    <>
                      <div className="lg-dep-section">
                        <h4>
                          <ArrowUpLeft size={14} aria-hidden="true" />
                          Upstream Dependencies ({detail.total_upstream})
                        </h4>
                        {detail.upstream_nodes.length > 0 ? (
                          <div className="lg-dep-chips">
                            {detail.upstream_nodes.map((node) => (
                              <button
                                key={node.slug}
                                type="button"
                                className="lg-dep-chip upstream"
                                onClick={() => setSelectedSlug(node.slug)}
                              >
                                {node.name}
                              </button>
                            ))}
                          </div>
                        ) : (
                          <p className="discovery-lineage-empty">Source ingestion asset (no upstream).</p>
                        )}
                      </div>

                      <div className="lg-dep-section">
                        <h4>
                          <ArrowDownRight size={14} aria-hidden="true" />
                          Downstream Dependencies ({detail.total_downstream})
                        </h4>
                        {detail.downstream_nodes.length > 0 ? (
                          <div className="lg-dep-chips">
                            {detail.downstream_nodes.map((node) => (
                              <button
                                key={node.slug}
                                type="button"
                                className="lg-dep-chip downstream"
                                onClick={() => setSelectedSlug(node.slug)}
                              >
                                {node.name}
                              </button>
                            ))}
                          </div>
                        ) : (
                          <p className="discovery-lineage-empty">Terminal consumer asset (no downstream).</p>
                        )}
                      </div>
                    </>
                  ) : null}

                  {directEdges.length > 0 ? (
                    <div className="lg-dep-section">
                      <h4>Direct Relationships</h4>
                      <ul className="lg-rel-list">
                        {directEdges.map((edge) => (
                          <li key={edge.id} className="lg-rel-item">
                            <div className="lg-rel-flow">
                              <span>{edge.source_slug}</span>
                              <ArrowRight size={12} aria-hidden="true" />
                              <span>{edge.target_slug}</span>
                            </div>
                            <span className="lg-rel-type">{edge.relationship_type}</span>
                            <p>{edge.description}</p>
                          </li>
                        ))}
                      </ul>
                    </div>
                  ) : null}

                  <button
                    type="button"
                    className="btn btn-primary"
                    style={{ width: '100%' }}
                    onClick={() => onOpenInDiscovery(activeNode.slug)}
                  >
                    Open in Data Discovery
                    <ExternalLink size={14} aria-hidden="true" />
                  </button>
                </div>
              )}
            </aside>
          </div>
        )}
      </SectionCard>
    </div>
  )
}

export function DataLineagePage(props: DataLineagePageProps) {
  return (
    <ReactFlowProvider>
      <DataLineageCanvasView {...props} />
    </ReactFlowProvider>
  )
}
