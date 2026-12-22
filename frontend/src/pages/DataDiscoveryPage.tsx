import { useCallback, useEffect, useState } from 'react'
import { AlertCircle, Info, RefreshCw, Search } from 'lucide-react'
import { EmptyState } from '../components/EmptyState'
import { getAssetDetail, listAssets } from '../services/api'
import type { AssetDetail, AssetLineageRef, AssetSummary } from '../types/assets'
import '../discovery-modern.css'

function formatUpdatedAt(isoDate: string): string {
  const parsed = new Date(isoDate)
  if (Number.isNaN(parsed.getTime())) return '—'
  return parsed.toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function typeClass(value: string): string {
  const lower = value.toLowerCase()
  if (lower === 'view') return 'view'
  if (lower === 'mart') return 'mart'
  return 'table'
}

interface DataDiscoveryPageProps {
  initialSelectedSlug?: string | null
  onConsumedInitialSlug?: () => void
}

function LineageGroup({
  title,
  emptyText,
  edges,
  onSelectSlug,
}: {
  title: string
  emptyText: string
  edges: AssetLineageRef[]
  onSelectSlug: (slug: string) => void
}) {
  return (
    <div className="dd-lineage-box">
      <div className="dd-lineage-head">
        <span>{title}</span>
        <span className="dd-lineage-count">{edges.length}</span>
      </div>
      {edges.length > 0 ? (
        edges.map((edge) => (
          <button
            key={edge.slug}
            type="button"
            className="dd-lineage-card"
            onClick={() => onSelectSlug(edge.slug)}
          >
            <div>
              <div className="dd-mono" style={{ fontSize: 12, fontWeight: 500, color: '#1C1C1C' }}>
                {edge.name}
              </div>
              <div style={{ fontSize: 12, color: '#5F6672' }}>
                {edge.schema_name} · {edge.domain} · {edge.asset_type}
              </div>
            </div>
            <span className="dd-type-badge view">
              {edge.relationship_type.replace(/_/g, ' ')}
            </span>
          </button>
        ))
      ) : (
        <p className="dd-lineage-empty">{emptyText}</p>
      )}
    </div>
  )
}

export function DataDiscoveryPage({
  initialSelectedSlug = null,
  onConsumedInitialSlug,
}: DataDiscoveryPageProps = {}) {
  const [searchInput, setSearchInput] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [domainFilter, setDomainFilter] = useState('')
  const [typeFilter, setTypeFilter] = useState('')

  const [assets, setAssets] = useState<AssetSummary[]>([])
  const [domains, setDomains] = useState<string[]>([])
  const [assetTypes, setAssetTypes] = useState<string[]>([])
  const [listLoading, setListLoading] = useState(true)
  const [listError, setListError] = useState<string | null>(null)

  const [selectedSlug, setSelectedSlug] = useState<string | null>(null)
  const [detail, setDetail] = useState<AssetDetail | null>(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [detailError, setDetailError] = useState<string | null>(null)

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedSearch(searchInput.trim())
    }, 220)
    return () => window.clearTimeout(timer)
  }, [searchInput])

  const loadCatalog = useCallback(async () => {
    setListLoading(true)
    setListError(null)
    try {
      const response = await listAssets({
        search: debouncedSearch || undefined,
        domain: domainFilter || undefined,
        asset_type: typeFilter || undefined,
      })
      setAssets(response.items)
      setDomains(response.domains)
      setAssetTypes(response.asset_types)
      setSelectedSlug((current) => {
        if (current && response.items.some((item) => item.slug === current)) {
          return current
        }
        return response.items[0]?.slug ?? null
      })
    } catch (error: unknown) {
      setListError(
        error instanceof Error
          ? error.message
          : 'Unable to load assets from the FastAPI catalog endpoint.',
      )
      setAssets([])
    } finally {
      setListLoading(false)
    }
  }, [debouncedSearch, domainFilter, typeFilter])

  useEffect(() => {
    if (!initialSelectedSlug) return
    setSearchInput('')
    setDebouncedSearch('')
    setDomainFilter('')
    setTypeFilter('')
    setSelectedSlug(initialSelectedSlug)
    onConsumedInitialSlug?.()
  }, [initialSelectedSlug, onConsumedInitialSlug])

  useEffect(() => {
    void loadCatalog()
  }, [loadCatalog])

  const loadDetail = useCallback(async (slug: string) => {
    setDetailLoading(true)
    setDetailError(null)
    try {
      const result = await getAssetDetail(slug)
      setDetail(result)
    } catch (error: unknown) {
      setDetailError(
        error instanceof Error
          ? error.message
          : 'Unable to retrieve asset details from the backend.',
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

  const hasFilters = Boolean(searchInput.trim() || domainFilter || typeFilter)

  function handleResetFilters() {
    setSearchInput('')
    setDebouncedSearch('')
    setDomainFilter('')
    setTypeFilter('')
  }

  function handleSelectLineageAsset(slug: string) {
    setSelectedSlug(slug)
    if (!assets.some((item) => item.slug === slug)) {
      handleResetFilters()
    }
  }

  return (
    <div className="dd-modern-shell">
      {/* Page Header */}
      <header className="dd-header">
        <div>
          <p className="dd-eyebrow">Data Catalog · PostgreSQL 16</p>
          <h2 className="dd-title">Data Discovery</h2>
          <p className="dd-subtitle">
            Browse registered datasets, inspect technical and business metadata, review column
            schemas, and trace upstream and downstream lineage relationships.
          </p>
        </div>
        <div className="dd-header-actions">
          <span className="dd-pill-muted">Synthetic Demo Data</span>
          <button
            type="button"
            className="dd-btn-primary"
            onClick={() => {
              void loadCatalog()
              if (selectedSlug) void loadDetail(selectedSlug)
            }}
            disabled={listLoading}
          >
            <RefreshCw
              size={14}
              className={listLoading ? 'spin' : undefined}
              aria-hidden="true"
            />
            {listLoading ? 'Loading…' : 'Refresh Catalog'}
          </button>
        </div>
      </header>

      {/* Transparency Banner */}
      <aside aria-label="Synthetic dataset disclosure" className="dd-notice">
        <Info size={16} style={{ flexShrink: 0, marginTop: 1 }} aria-hidden="true" />
        <p style={{ margin: 0 }}>
          <strong>Synthetic demo dataset:</strong> Records below are stored in your local database
          via FastAPI (<code className="dd-mono">/api/v1/assets</code>) using fictional metadata for
          PS02 demonstration — not live production warehouse assets.
        </p>
      </aside>

      {/* Catalog Explorer Card */}
      <section className="dd-explorer">
        <div className="dd-explorer-head">
          <div className="dd-explorer-title-group">
            <h3 className="dd-explorer-title">Catalog Explorer</h3>
            <span className="dd-status-pill">
              <span className="dd-status-dot" aria-hidden="true" />
              API Connected
            </span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <span className="dd-count-label">
              {listLoading
                ? 'Loading assets…'
                : `${assets.length} synthetic ${assets.length === 1 ? 'asset' : 'assets'} matching current filters`}
            </span>
            {hasFilters ? (
              <button
                type="button"
                className="dd-btn-secondary"
                onClick={handleResetFilters}
              >
                Reset Filters
              </button>
            ) : null}
          </div>
        </div>

        {/* Search & Filter Toolbar */}
        <div className="dd-toolbar">
          <div className="dd-search-box">
            <Search size={15} color="#5F6672" aria-hidden="true" />
            <label htmlFor="catalog-search" className="sr-only">
              Search catalog
            </label>
            <input
              id="catalog-search"
              type="search"
              className="dd-search-input"
              placeholder="Search by name, schema, owner, source, or description..."
              value={searchInput}
              onChange={(event) => setSearchInput(event.target.value)}
            />
          </div>

          <label htmlFor="domain-filter" className="sr-only">
            Domain filter
          </label>
          <select
            id="domain-filter"
            className="dd-select"
            value={domainFilter}
            onChange={(event) => setDomainFilter(event.target.value)}
          >
            <option value="">All domains</option>
            {domains.map((domain) => (
              <option key={domain} value={domain}>
                {domain}
              </option>
            ))}
          </select>

          <label htmlFor="type-filter" className="sr-only">
            Asset type filter
          </label>
          <select
            id="type-filter"
            className="dd-select"
            value={typeFilter}
            onChange={(event) => setTypeFilter(event.target.value)}
          >
            <option value="">All types</option>
            {assetTypes.map((type) => (
              <option key={type} value={type}>
                {type.charAt(0).toUpperCase() + type.slice(1)}
              </option>
            ))}
          </select>
        </div>

        {listError ? (
          <div className="dd-detail">
            <EmptyState
              icon={<AlertCircle size={20} />}
              title="Catalog API unavailable"
              description={listError}
              action={
                <button
                  type="button"
                  className="dd-btn-primary"
                  onClick={() => void loadCatalog()}
                >
                  Retry
                </button>
              }
            />
          </div>
        ) : (
          <div className="dd-split">
            {/* Left: Asset List */}
            <div className="dd-asset-list">
              {assets.length > 0 ? (
                assets.map((asset) => {
                  const isActive = asset.slug === selectedSlug
                  return (
                    <button
                      key={asset.slug}
                      type="button"
                      className={`dd-asset-item${isActive ? ' active' : ''}`}
                      onClick={() => setSelectedSlug(asset.slug)}
                    >
                      <div className="dd-asset-top">
                        <div>
                          <div className="dd-asset-name">{asset.name}</div>
                          <div className="dd-asset-fqn">
                            {asset.schema_name}.{asset.name}
                          </div>
                        </div>
                        <span className={`dd-type-badge ${typeClass(asset.asset_type)}`}>
                          {asset.asset_type}
                        </span>
                      </div>
                      <p className="dd-asset-desc">{asset.business_description}</p>
                      <div className="dd-asset-foot">
                        <span>{asset.domain}</span>
                        <span>
                          {asset.column_count} cols · ↑{asset.upstream_count} · ↓
                          {asset.downstream_count}
                        </span>
                      </div>
                    </button>
                  )
                })
              ) : !listLoading ? (
                <div className="dd-detail">
                  <EmptyState
                    icon={<Search size={18} />}
                    title="No matching assets"
                    description="Try clearing your search term or resetting the domain/type filters."
                  />
                </div>
              ) : null}
            </div>

            {/* Right: Asset Detail Panel */}
            <article className="dd-detail">
              {detailLoading ? (
                <p style={{ margin: 0, fontSize: 12, color: '#5F6672' }}>
                  Loading asset metadata…
                </p>
              ) : detailError ? (
                <EmptyState
                  icon={<AlertCircle size={18} />}
                  title="Could not load asset details"
                  description={detailError}
                />
              ) : detail ? (
                <>
                  <header className="dd-detail-head">
                    <div>
                      <div className="dd-detail-fqn">
                        <span>
                          {detail.schema_name}.{detail.name}
                        </span>
                        <span>·</span>
                        <span>{detail.domain}</span>
                      </div>
                      <h3 className="dd-detail-name">{detail.name}</h3>
                    </div>
                    <div className="dd-detail-badges">
                      <span className="dd-type-badge active-header">{detail.asset_type}</span>
                      <span className="dd-type-badge">SYNTHETIC DEMO</span>
                    </div>
                  </header>

                  {/* 4 Metadata Tiles */}
                  <div className="dd-meta-grid">
                    <div className="dd-meta-tile blue">
                      <span className="dd-meta-label">Owner</span>
                      <span className="dd-meta-val">{detail.owner}</span>
                    </div>
                    <div className="dd-meta-tile lavender">
                      <span className="dd-meta-label">Source System</span>
                      <span className="dd-meta-val">{detail.source_system}</span>
                    </div>
                    <div className="dd-meta-tile">
                      <span className="dd-meta-label">Update Frequency</span>
                      <span className="dd-meta-val">{detail.update_frequency}</span>
                    </div>
                    <div className="dd-meta-tile">
                      <span className="dd-meta-label">Catalog Updated</span>
                      <span className="dd-meta-val dd-mono">
                        {formatUpdatedAt(detail.updated_at)}
                      </span>
                    </div>
                  </div>

                  {/* Descriptions */}
                  <div className="dd-desc-grid">
                    <div className="dd-desc-box">
                      <span className="dd-meta-label">Business Description</span>
                      <p>{detail.business_description}</p>
                    </div>
                    <div className="dd-desc-box">
                      <span className="dd-meta-label">Technical Description</span>
                      <p>{detail.technical_description}</p>
                    </div>
                  </div>

                  {/* Tags */}
                  {detail.tags.length > 0 ? (
                    <div className="dd-tags">
                      {detail.tags.map((tag) => (
                        <span key={tag} className="dd-tag">
                          #{tag}
                        </span>
                      ))}
                    </div>
                  ) : null}

                  {/* Schema & Columns */}
                  <div className="dd-section-block">
                    <div className="dd-section-head">
                      <h4>Schema &amp; Columns</h4>
                      <span className="dd-count-label">{detail.columns.length} columns</span>
                    </div>
                    <div className="dd-table-wrap">
                      <table className="dd-schema-table">
                        <thead>
                          <tr>
                            <th scope="col">#</th>
                            <th scope="col">Column</th>
                            <th scope="col">Type</th>
                            <th scope="col">Constraints</th>
                            <th scope="col">Description</th>
                          </tr>
                        </thead>
                        <tbody>
                          {detail.columns.map((col) => (
                            <tr key={col.id}>
                              <td className="dd-mono" style={{ color: '#5F6672' }}>
                                {col.ordinal_position}
                              </td>
                              <td className="dd-mono" style={{ fontWeight: 500 }}>
                                {col.name}
                              </td>
                              <td className="dd-mono" style={{ color: '#525760' }}>
                                {col.data_type}
                              </td>
                              <td>
                                {col.is_primary_key ? (
                                  <span className="dd-constraint pk">PK</span>
                                ) : null}
                                {!col.is_nullable ? (
                                  <span className="dd-constraint nn">Not Null</span>
                                ) : (
                                  <span className="dd-constraint nn">Nullable</span>
                                )}
                              </td>
                              <td style={{ color: '#525760' }}>{col.description}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>

                  {/* Lineage Relationships */}
                  <div className="dd-section-block">
                    <div className="dd-section-head">
                      <h4>Lineage Relationships</h4>
                      <span className="dd-count-label">
                        {detail.upstream.length} upstream · {detail.downstream.length} downstream
                      </span>
                    </div>
                    <div className="dd-desc-grid">
                      <LineageGroup
                        title="Upstream Sources"
                        emptyText="No upstream dependencies — this is a source ingestion asset."
                        edges={detail.upstream}
                        onSelectSlug={handleSelectLineageAsset}
                      />
                      <LineageGroup
                        title="Downstream Consumers"
                        emptyText="No downstream consumers registered."
                        edges={detail.downstream}
                        onSelectSlug={handleSelectLineageAsset}
                      />
                    </div>
                  </div>
                </>
              ) : (
                <p style={{ margin: 0, fontSize: 12, color: '#5F6672' }}>
                  Select an asset from the catalog list to inspect its metadata, schema, and
                  lineage relationships.
                </p>
              )}
            </article>
          </div>
        )}
      </section>
    </div>
  )
}
