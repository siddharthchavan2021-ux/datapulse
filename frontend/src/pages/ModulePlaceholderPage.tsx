import { ArrowLeft, ArrowRight, Layers, Search } from 'lucide-react'
import { EmptyState } from '../components/EmptyState'
import { NavIcon } from '../components/NavIcon'
import { SectionCard } from '../components/SectionCard'
import { StatusBadge } from '../components/StatusBadge'
import type { ModulePlaceholderSpec, NavId } from '../types/dashboard'

interface ModulePlaceholderPageProps {
  spec: ModulePlaceholderSpec
  onBackToOverview: (id: NavId) => void
}

export function ModulePlaceholderPage({ spec, onBackToOverview }: ModulePlaceholderPageProps) {
  return (
    <>
      <section className="placeholder-banner" aria-label={`${spec.title} placeholder notice`}>
        <div className="placeholder-banner-left">
          <span className="placeholder-banner-icon" aria-hidden="true">
            <NavIcon id={spec.id} size={20} />
          </span>
          <div>
            <StatusBadge variant="placeholder" label="Visual Placeholder · No Live Data" />
            <h2>{spec.title}</h2>
            <p>{spec.summary}</p>
          </div>
        </div>
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          onClick={() => onBackToOverview('overview')}
        >
          <ArrowLeft size={14} aria-hidden="true" />
          Back to Overview
        </button>
      </section>

      <section className="capabilities-grid" aria-label="Planned capabilities">
        {spec.capabilities.map((capability, index) => (
          <article key={capability.title} className="capability-card">
            <span className="capability-index">
              {spec.eyebrow} · 0{index + 1}
            </span>
            <h3>{capability.title}</h3>
            <p>{capability.description}</p>
          </article>
        ))}
      </section>

      <SectionCard
        title="Workspace Layout Preview"
        subtitle={`Structural UI preview only. Live data will bind to ${spec.plannedEndpoint} once implemented in FastAPI.`}
        badge={<StatusBadge variant="neutral" label={spec.plannedEndpoint} />}
      >
        {spec.previewKind === 'table' && spec.tableColumns ? (
          <>
            <div className="wireframe-toolbar" aria-hidden="true">
              <div className="wireframe-input">
                <Search size={14} />
                Filter controls (enabled once backend route is connected)
              </div>
              <span className="wireframe-chip">Domain: All</span>
              <span className="wireframe-chip">Status: All</span>
            </div>
            <div className="table-scroll">
              <table className="schema-table">
                <thead>
                  <tr>
                    {spec.tableColumns.map((column) => (
                      <th key={column} scope="col">
                        {column}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td colSpan={spec.tableColumns.length}>
                      <EmptyState
                        icon={<Layers size={20} />}
                        title={`No live ${spec.title.toLowerCase()} records loaded`}
                        description={`This table schema is a visual placeholder awaiting data from ${spec.plannedEndpoint} and PostgreSQL 16.`}
                      />
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </>
        ) : null}

        {spec.previewKind === 'lineage' && spec.lineageStages ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div className="lineage-blueprint" aria-label="Conceptual lineage architecture stages">
              {spec.lineageStages.map((stage, index) => (
                <div key={stage.title} style={{ display: 'contents' }}>
                  <div className="lineage-stage">
                    <span className="lineage-stage-label">{stage.label}</span>
                    <strong>{stage.title}</strong>
                    <span>{stage.detail}</span>
                  </div>
                  {index < spec.lineageStages!.length - 1 ? (
                    <div className="lineage-connector" aria-hidden="true">
                      <ArrowRight size={20} />
                    </div>
                  ) : null}
                </div>
              ))}
            </div>
            <EmptyState
              icon={<Layers size={20} />}
              title="Conceptual diagram — no live edges rendered"
              description={`Graph nodes and dependency edges will render dynamically once ${spec.plannedEndpoint} is connected.`}
            />
          </div>
        ) : null}

        {spec.previewKind === 'matrix' && spec.matrixItems ? (
          <div className="matrix-grid">
            {spec.matrixItems.map((item) => (
              <div key={item.title} className="matrix-slot">
                <div>
                  <strong>{item.title}</strong>
                  <span>{item.description}</span>
                </div>
                <span className="matrix-value">{item.status}</span>
              </div>
            ))}
          </div>
        ) : null}
      </SectionCard>
    </>
  )
}
