import { Activity, X } from 'lucide-react'
import { NAV_ITEMS } from '../data/navigation'
import type { HealthState, NavId, SystemHealthSnapshot } from '../types/dashboard'
import { NavIcon } from './NavIcon'

interface SidebarProps {
  activeNav: NavId
  isOpen: boolean
  health: SystemHealthSnapshot
  onSelectNav: (id: NavId) => void
  onClose: () => void
}

function stateLabel(state: HealthState): string {
  if (state === 'connected') return 'Online'
  if (state === 'error') return 'Offline'
  return 'Checking'
}

export function Sidebar({ activeNav, isOpen, health, onSelectNav, onClose }: SidebarProps) {
  const workspaceItems = NAV_ITEMS.filter((item) => item.group === 'workspace')
  const intelligenceItems = NAV_ITEMS.filter((item) => item.group === 'intelligence')

  function handleSelect(id: NavId) {
    onSelectNav(id)
    onClose()
  }

  return (
    <>
      <div
        className={`sidebar-backdrop${isOpen ? ' open' : ''}`}
        onClick={onClose}
        aria-hidden="true"
      />
      <aside
        className={`sidebar${isOpen ? ' open' : ''}`}
        aria-label="Primary sidebar navigation"
      >
        <div className="sidebar-header">
          <button
            type="button"
            className="brand-lockup"
            onClick={() => handleSelect('overview')}
            aria-label="DataPulse home"
          >
            <span className="brand-mark" aria-hidden="true">
              <Activity size={20} strokeWidth={2.2} />
            </span>
            <span className="brand-copy">
              <strong>DataPulse</strong>
              <span>BY NEXORA · PS02</span>
            </span>
          </button>
          <button
            type="button"
            className="sidebar-close"
            onClick={onClose}
            aria-label="Close navigation menu"
          >
            <X size={18} />
          </button>
        </div>

        <nav className="sidebar-nav" aria-label="Dashboard sections">
          <div className="nav-group">
            <p className="nav-group-label" id="nav-group-workspace">
              Workspace
            </p>
            <div role="group" aria-labelledby="nav-group-workspace">
              {workspaceItems.map((item) => {
                const isActive = activeNav === item.id
                return (
                  <button
                    key={item.id}
                    type="button"
                    className={`nav-item${isActive ? ' active' : ''}`}
                    aria-current={isActive ? 'page' : undefined}
                    onClick={() => handleSelect(item.id)}
                  >
                    <span className="nav-item-icon">
                      <NavIcon id={item.id} />
                    </span>
                    <span className="nav-item-label">{item.label}</span>
                    {item.navTag ? (
                      <span className="nav-item-tag demo">{item.navTag}</span>
                    ) : item.isLiveBacked ? (
                      <span className="nav-item-tag">Live</span>
                    ) : null}
                  </button>
                )
              })}
            </div>
          </div>

          <div className="nav-group">
            <p className="nav-group-label" id="nav-group-intelligence">
              Intelligence &amp; Trust
            </p>
            <div role="group" aria-labelledby="nav-group-intelligence">
              {intelligenceItems.map((item) => {
                const isActive = activeNav === item.id
                return (
                  <button
                    key={item.id}
                    type="button"
                    className={`nav-item${isActive ? ' active' : ''}`}
                    aria-current={isActive ? 'page' : undefined}
                    onClick={() => handleSelect(item.id)}
                  >
                    <span className="nav-item-icon">
                      <NavIcon id={item.id} />
                    </span>
                    <span className="nav-item-label">{item.label}</span>
                  </button>
                )
              })}
            </div>
          </div>
        </nav>

        <div className="sidebar-footer">
          <div className="sidebar-status-box" aria-live="polite">
            <span className="sidebar-status-title">Live Infrastructure</span>
            <div className="sidebar-status-row">
              <span>FastAPI</span>
              <span className="sidebar-status-value">
                <span className={`dot ${health.api.state}`} aria-hidden="true" />
                {stateLabel(health.api.state)}
              </span>
            </div>
            <div className="sidebar-status-row">
              <span>PostgreSQL 16</span>
              <span className="sidebar-status-value">
                <span className={`dot ${health.database.state}`} aria-hidden="true" />
                {stateLabel(health.database.state)}
              </span>
            </div>
          </div>
          <div className="sidebar-meta">WCE HACKATHON 2027 · LOCAL DEV</div>
        </div>
      </aside>
    </>
  )
}
