import type { ReactNode } from 'react'
import { StatusBadge } from './StatusBadge'
import type { StatusBadgeVariant } from './StatusBadge'

interface KpiCardProps {
  label: string
  value: string
  icon: ReactNode
  statusLabel: string
  statusVariant: StatusBadgeVariant
  sourceNote: string
  isPlaceholder?: boolean
}

export function KpiCard({
  label,
  value,
  icon,
  statusLabel,
  statusVariant,
  sourceNote,
  isPlaceholder = false,
}: KpiCardProps) {
  return (
    <article className="kpi-card" aria-label={label}>
      <div className="kpi-card-top">
        <div className="kpi-icon" aria-hidden="true">
          {icon}
        </div>
        <StatusBadge variant={statusVariant} label={statusLabel} />
      </div>
      <div className="kpi-body">
        <span className="kpi-label">{label}</span>
        <strong className={`kpi-value${isPlaceholder ? ' is-placeholder' : ''}`}>{value}</strong>
      </div>
      <div className="kpi-foot">
        <span>{sourceNote}</span>
      </div>
    </article>
  )
}
