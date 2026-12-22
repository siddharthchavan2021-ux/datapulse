import { useCallback, useEffect, useState } from 'react'
import { AlertCircle, CheckCircle2, Info, Play } from 'lucide-react'
import { EmptyState } from '../components/EmptyState'
import {
  activateDatasetScenario,
  listDatasetScenarios,
  previewDatasetScenario,
} from '../services/api'
import type { DatasetScenario, DatasetScenarioPreview } from '../services/api'
import '../scenarios-modern.css'

interface ScenariosPageProps {
  onScenarioActivated?: (message: string) => void
}

export function ScenariosPage({ onScenarioActivated }: ScenariosPageProps = {}) {
  const [scenarios, setScenarios] = useState<DatasetScenario[]>([])
  const [activeId, setActiveId] = useState<string>('baseline')
  const [selectedId, setSelectedId] = useState<string>('baseline')
  const [selectedTable, setSelectedTable] = useState<string>('')
  const [preview, setPreview] = useState<DatasetScenarioPreview | null>(null)
  const [loading, setLoading] = useState(true)
  const [previewLoading, setPreviewLoading] = useState(false)
  const [activating, setActivating] = useState(false)
  const [toast, setToast] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const loadList = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const resp = await listDatasetScenarios()
      setScenarios(resp.items)
      setActiveId(resp.active_scenario_id)
      setSelectedId(resp.active_scenario_id || resp.items[0]?.id || 'baseline')
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : 'Could not load dataset scenarios from FastAPI.',
      )
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void loadList()
  }, [loadList])

  const loadPreview = useCallback(async (scenarioId: string, table?: string) => {
    setPreviewLoading(true)
    try {
      const resp = await previewDatasetScenario(scenarioId, table, 15)
      setPreview(resp)
      setSelectedTable(resp.table)
    } catch {
      setPreview(null)
    } finally {
      setPreviewLoading(false)
    }
  }, [])

  useEffect(() => {
    if (!selectedId) return
    setToast(null)
    void loadPreview(selectedId)
  }, [selectedId, loadPreview])

  async function handleActivate() {
    setActivating(true)
    setToast(null)
    try {
      const resp = await activateDatasetScenario(selectedId)
      setActiveId(resp.active_scenario_id)
      setToast(resp.message)
      setScenarios((prev) =>
        prev.map((s) => ({ ...s, is_active: s.id === resp.active_scenario_id })),
      )
      onScenarioActivated?.(resp.message)
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to activate scenario.')
    } finally {
      setActivating(false)
    }
  }

  const selectedScenario = scenarios.find((s) => s.id === selectedId) ?? null
  const activeScenario = scenarios.find((s) => s.id === activeId) ?? null

  return (
    <div className="sc-modern-shell">
      <header className="sc-header">
        <div>
          <p className="sc-eyebrow">Synthetic Datasets · Scenario Selector</p>
          <h2 className="sc-title">Scenario &amp; Dataset Selection</h2>
          <p className="sc-subtitle">
            Pick a clean baseline or controlled failure scenario. DataPulse automatically selects
            the required CSV dataset, highlights expected vs. actual counts, and previews the rows.
          </p>
        </div>
        {activeScenario ? (
          <span className="sc-active-pill">Active: {activeScenario.name}</span>
        ) : null}
      </header>

      <aside className="sc-notice" role="note">
        <Info size={16} style={{ flexShrink: 0, marginTop: 1 }} aria-hidden="true" />
        <p style={{ margin: 0 }}>
          <strong>Reproducible prototype datasets:</strong> Generated from{' '}
          <code style={{ fontFamily: 'JetBrains Mono, monospace' }}>data/generate_datasets.py</code>{' '}
          covering all 6 core business tables (Customers, Sellers, Products, Orders, Order Items,
          Payments) plus 6 isolated failure scenario batches.
        </p>
      </aside>

      {error ? (
        <div className="sc-preview-panel">
          <EmptyState
            icon={<AlertCircle size={20} />}
            title="Could not load scenarios"
            description={error}
            action={
              <button
                type="button"
                className="sc-btn-primary"
                onClick={() => void loadList()}
              >
                Retry
              </button>
            }
          />
        </div>
      ) : loading ? (
        <p style={{ margin: 0, fontSize: 12, color: '#5F6672' }}>Loading scenarios…</p>
      ) : (
        <>
          {/* Scenario Cards */}
          <section aria-label="Available dataset scenarios" className="sc-grid">
            {scenarios.map((scenario) => {
              const isSelected = scenario.id === selectedId
              return (
                <button
                  key={scenario.id}
                  type="button"
                  className={`sc-card${isSelected ? ' selected' : ''}`}
                  onClick={() => setSelectedId(scenario.id)}
                >
                  <div className="sc-card-top">
                    <span className={`sc-pill ${scenario.severity}`}>{scenario.severity}</span>
                    {scenario.id === activeId ? (
                      <span className="sc-pill neutral">Active</span>
                    ) : null}
                  </div>
                  <h3 className="sc-card-title">{scenario.name}</h3>
                  <p className="sc-card-desc">{scenario.description}</p>
                  <div className="sc-card-foot">
                    <span>{scenario.primary_table}.csv</span>
                    <span>
                      {scenario.actual_rows}/{scenario.expected_rows} rows
                    </span>
                  </div>
                </button>
              )
            })}
          </section>

          {/* Selected Scenario Dataset Preview */}
          {selectedScenario ? (
            <section className="sc-preview-panel">
              <div className="sc-preview-head">
                <div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                    <h3 style={{ margin: 0, fontSize: 16, fontWeight: 700 }}>
                      {selectedScenario.name}
                    </h3>
                    <span className={`sc-pill ${selectedScenario.severity}`}>
                      {selectedScenario.severity}
                    </span>
                  </div>
                  <p style={{ margin: '4px 0 0', fontSize: 12, color: '#525760' }}>
                    {selectedScenario.description}
                  </p>
                </div>

                <button
                  type="button"
                  className="sc-btn-primary"
                  disabled={activating || selectedScenario.id === activeId}
                  onClick={() => void handleActivate()}
                >
                  {selectedScenario.id === activeId ? (
                    <>
                      <CheckCircle2 size={14} aria-hidden="true" />
                      Selected Dataset Active
                    </>
                  ) : (
                    <>
                      <Play size={14} aria-hidden="true" />
                      {activating ? 'Selecting…' : 'Use This Scenario Dataset'}
                    </>
                  )}
                </button>
              </div>

              {toast ? <div className="sc-toast">{toast}</div> : null}

              <div className="sc-meta-row">
                <div className="sc-meta-tile">
                  <span className="sc-meta-label">Expected Rows</span>
                  <span className="sc-meta-value">{selectedScenario.expected_rows}</span>
                </div>
                <div className="sc-meta-tile">
                  <span className="sc-meta-label">Actual Rows</span>
                  <span className="sc-meta-value">{selectedScenario.actual_rows}</span>
                </div>
                <div className="sc-meta-tile">
                  <span className="sc-meta-label">Tables Included</span>
                  <span className="sc-meta-value" style={{ fontSize: 14 }}>
                    {selectedScenario.tables.join(', ')}
                  </span>
                </div>
              </div>

              {selectedScenario.issues.length > 0 ? (
                <div className="sc-issues">
                  {selectedScenario.issues.map((issue) => (
                    <span
                      key={issue}
                      className={`sc-pill ${
                        selectedScenario.severity === 'critical' ? 'critical' : 'warning'
                      }`}
                    >
                      {issue}
                    </span>
                  ))}
                </div>
              ) : null}

              {preview?.execution_log ? (
                <div className="sc-log-box">
                  <strong>
                    [{preview.execution_log.status}] {preview.execution_log.pipeline_id} ·{' '}
                    {preview.execution_log.batch_id}
                  </strong>
                  <span>
                    {preview.execution_log.error_code}: {preview.execution_log.message}
                  </span>
                </div>
              ) : null}

              {selectedScenario.tables.length > 1 ? (
                <div className="sc-table-tabs" role="tablist" aria-label="Dataset tables">
                  {selectedScenario.tables.map((tbl) => (
                    <button
                      key={tbl}
                      type="button"
                      role="tab"
                      aria-selected={selectedTable === tbl}
                      className={`sc-tab-btn${selectedTable === tbl ? ' active' : ''}`}
                      onClick={() => void loadPreview(selectedScenario.id, tbl)}
                    >
                      {tbl}.csv
                    </button>
                  ))}
                </div>
              ) : null}

              {previewLoading ? (
                <p style={{ margin: 0, fontSize: 12, color: '#5F6672' }}>Loading CSV preview…</p>
              ) : preview ? (
                <div className="sc-table-wrap">
                  <table className="sc-table">
                    <thead>
                      <tr>
                        {preview.columns.map((col) => (
                          <th key={col} scope="col">
                            {col}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {preview.rows.map((row, rIdx) => (
                        <tr key={rIdx}>
                          {preview.columns.map((col) => {
                            const val = row[col] ?? ''
                            const isEmpty = val === ''
                            const isNeg =
                              (col === 'quantity' || col === 'price') && Number(val) < 0
                            return (
                              <td
                                key={col}
                                className={
                                  isEmpty ? 'cell-empty' : isNeg ? 'cell-neg' : undefined
                                }
                              >
                                {isEmpty ? 'NULL' : val}
                              </td>
                            )
                          })}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : null}
              {preview ? (
                <span style={{ fontSize: 11, color: '#5F6672' }}>
                  Showing first {preview.rows.length} of {preview.total_rows} rows from{' '}
                  <code>{preview.table}.csv</code>
                </span>
              ) : null}
            </section>
          ) : null}
        </>
      )}
    </div>
  )
}
