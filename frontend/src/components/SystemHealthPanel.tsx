import { Database, ExternalLink, RefreshCw, Server } from 'lucide-react'
import { API_BASE_URL } from '../services/api'
import type { HealthState, ServiceHealth, SystemHealthSnapshot } from '../types/dashboard'
import { SectionCard } from './SectionCard'
import { StatusBadge } from './StatusBadge'
import type { StatusBadgeVariant } from './StatusBadge'

interface SystemHealthPanelProps {
  health: SystemHealthSnapshot
  onRefresh: () => void
}

function getBadgeProps(state: HealthState): { variant: StatusBadgeVariant; label: string } {
  if (state === 'connected') return { variant: 'success', label: 'Connected' }
  if (state === 'error') return { variant: 'error', label: 'Unavailable' }
  return { variant: 'checking', label: 'Checking' }
}

function getDocsUrl(): string {
  try {
    const parsed = new URL(API_BASE_URL)
    return `${parsed.origin}/docs`
  } catch {
    return 'http://localhost:8000/docs'
  }
}

function HealthServiceTile({
  name,
  role,
  endpoint,
  service,
  icon,
}: {
  name: string
  role: string
  endpoint: string
  service: ServiceHealth
  icon: 'api' | 'db'
}) {
  const badge = getBadgeProps(service.state)
  return (
    <article className={`health-tile ${service.state}`}>
      <div className="health-tile-head">
        <div className="health-tile-id">
          <span className="health-tile-icon" aria-hidden="true">
            {icon === 'api' ? <Server size={17} /> : <Database size={17} />}
          </span>
          <div>
            <div className="health-tile-name">{name}</div>
            <div className="health-tile-role">{role}</div>
          </div>
        </div>
        <StatusBadge variant={badge.variant} label={badge.label} />
      </div>

      <dl className="health-meta-grid" style={{ margin: 0 }}>
        <div className="health-meta-item">
          <dt>Endpoint</dt>
          <dd title={endpoint}>{endpoint}</dd>
        </div>
        <div className="health-meta-item">
          <dt>Response Time</dt>
          <dd>{service.latencyMs !== null ? `${service.latencyMs} ms` : '—'}</dd>
        </div>
        <div className="health-meta-item">
          <dt>Reported Detail</dt>
          <dd title={service.detail}>{service.detail}</dd>
        </div>
        <div className="health-meta-item">
          <dt>Last Checked</dt>
          <dd>{service.lastChecked ?? 'Pending'}</dd>
        </div>
      </dl>

      {service.errorMessage ? (
        <p className="health-error-note" role="alert">
          {service.errorMessage}
        </p>
      ) : null}
    </article>
  )
}

export function SystemHealthPanel({ health, onRefresh }: SystemHealthPanelProps) {
  const allConnected =
    health.api.state === 'connected' && health.database.state === 'connected'
  const summaryLabel = health.isRefreshing
    ? 'Checking live endpoints…'
    : allConnected
      ? 'Both FastAPI and PostgreSQL 16 are responding normally.'
      : 'One or more backend services could not be reached. Ensure Docker and Uvicorn are running.'

  return (
    <SectionCard
      title="System Health"
      subtitle="Live connectivity checks against your local FastAPI backend and PostgreSQL 16 database."
      badge={<StatusBadge variant="success" label="Live API" />}
      actions={
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          onClick={onRefresh}
          disabled={health.isRefreshing}
        >
          <RefreshCw size={14} className={health.isRefreshing ? 'spin' : undefined} aria-hidden="true" />
          {health.isRefreshing ? 'Checking…' : 'Check Now'}
        </button>
      }
      footer={
        <>
          <span aria-live="polite">{summaryLabel}</span>
          <a
            href={getDocsUrl()}
            target="_blank"
            rel="noreferrer"
            className="health-docs-link"
          >
            FastAPI Docs
            <ExternalLink size={13} aria-hidden="true" />
          </a>
        </>
      }
    >
      <div className="health-services-grid" aria-live="polite">
        <HealthServiceTile
          name="FastAPI Backend"
          role="REST API Service"
          endpoint="/api/v1/health"
          service={health.api}
          icon="api"
        />
        <HealthServiceTile
          name="PostgreSQL 16"
          role="Docker Database · SELECT 1"
          endpoint="/api/v1/health/db"
          service={health.database}
          icon="db"
        />
      </div>

      <div className="health-endpoint-bar">
        <span style={{ fontSize: '0.78rem', color: 'var(--dp-text-muted)' }}>
          Configured API Base URL
        </span>
        <code className="endpoint-code">{API_BASE_URL}</code>
      </div>
    </SectionCard>
  )
}
