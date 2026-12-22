import { Clock } from 'lucide-react'
import type { ActivityEvent } from '../types/dashboard'
import { EmptyState } from './EmptyState'
import { SectionCard } from './SectionCard'
import { StatusBadge } from './StatusBadge'

interface RecentActivityPanelProps {
  events: ActivityEvent[]
}

export function RecentActivityPanel({ events }: RecentActivityPanelProps) {
  return (
    <SectionCard
      title="Recent Activity"
      subtitle="Health-check events observed in this browser session."
      badge={<StatusBadge variant="neutral" label="Session Log" />}
      footer={
        <span>
          Placeholder notice: Catalog, pipeline, and incident audit events await backend event APIs.
        </span>
      }
    >
      {events.length > 0 ? (
        <ul className="activity-list" aria-label="Observed system activity">
          {events.map((event) => (
            <li key={event.id} className="activity-item">
              <span className={`activity-marker ${event.tone}`} aria-hidden="true" />
              <div className="activity-content">
                <p className="activity-title">{event.title}</p>
                <p className="activity-detail">{event.detail}</p>
              </div>
              <time className="activity-time">{event.timestamp}</time>
            </li>
          ))}
        </ul>
      ) : (
        <EmptyState
          icon={<Clock size={20} />}
          title="No events recorded yet"
          description="Live FastAPI and PostgreSQL health checks will appear here as they complete in this session."
        />
      )}
    </SectionCard>
  )
}
