import { X } from 'lucide-react'
import { NAV_ITEMS } from '../data/navigation'
import type { NavId, SystemHealthSnapshot } from '../types/dashboard'
import { NavIcon } from './NavIcon'

interface SidebarProps {
  activeNav: NavId
  isOpen: boolean
  health: SystemHealthSnapshot
  onSelectNav: (id: NavId) => void
  onClose: () => void
}

export function Sidebar({ activeNav, isOpen, onSelectNav, onClose }: SidebarProps) {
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
            <span className="brand-mark" aria-hidden="true" style={{ padding: 0, overflow: 'hidden', background: '#040C0E' }}>
              <img
                src="/logo.jpg"
                alt=""
                style={{ width: '100%', height: '100%', objectFit: 'cover', display: 'block' }}
              />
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
          <div className="sidebar-meta">WCE HACKATHON 2027 · LOCAL DEV</div>
        </div>
      </aside>
    </>
  )
}
