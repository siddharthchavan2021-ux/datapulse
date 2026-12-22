import { useEffect, useRef, useState } from 'react'
import { ArrowRight, Bell, Menu, Search, X } from 'lucide-react'
import { NAV_ITEMS } from '../data/navigation'
import type { NavId, SystemHealthSnapshot } from '../types/dashboard'
import { StatusBadge } from './StatusBadge'

interface TopbarProps {
  pageTitle: string
  activeNav: NavId
  health: SystemHealthSnapshot
  onOpenMenu: () => void
  onSelectNav: (id: NavId) => void
}

export function Topbar({ pageTitle, activeNav, health, onOpenMenu, onSelectNav }: TopbarProps) {
  const [query, setQuery] = useState('')
  const [searchFocused, setSearchFocused] = useState(false)
  const [openMenu, setOpenMenu] = useState<'notifications' | 'profile' | null>(null)
  const searchRef = useRef<HTMLInputElement>(null)
  const controlsRef = useRef<HTMLDivElement>(null)

  const trimmedQuery = query.trim().toLowerCase()
  const filteredModules = NAV_ITEMS.filter(
    (item) =>
      !trimmedQuery ||
      item.label.toLowerCase().includes(trimmedQuery) ||
      item.shortDescription.toLowerCase().includes(trimmedQuery),
  )

  const hasConnectionIssue =
    health.api.state === 'error' || health.database.state === 'error'

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        setOpenMenu(null)
        setSearchFocused(false)
      } else if (
        event.key === '/' &&
        document.activeElement?.tagName !== 'INPUT' &&
        document.activeElement?.tagName !== 'TEXTAREA'
      ) {
        event.preventDefault()
        searchRef.current?.focus()
      }
    }

    function handleClickOutside(event: MouseEvent) {
      if (controlsRef.current && !controlsRef.current.contains(event.target as Node)) {
        setOpenMenu(null)
        setSearchFocused(false)
      }
    }

    document.addEventListener('keydown', handleKeyDown)
    document.addEventListener('mousedown', handleClickOutside)
    return () => {
      document.removeEventListener('keydown', handleKeyDown)
      document.removeEventListener('mousedown', handleClickOutside)
    }
  }, [])

  function handleJump(id: NavId) {
    onSelectNav(id)
    setQuery('')
    setSearchFocused(false)
  }

  return (
    <header className="topbar">
      <div className="topbar-left">
        <button
          type="button"
          className="mobile-menu-btn"
          onClick={onOpenMenu}
          aria-label="Open navigation menu"
        >
          <Menu size={19} />
        </button>
        <div className="page-heading-group">
          <div className="breadcrumb">DataPulse / {pageTitle}</div>
          <h1 className="topbar-title">{pageTitle}</h1>
        </div>
      </div>

      <div className="topbar-right" ref={controlsRef}>
        <div className="search-wrapper">
          <div className="search-field" role="search">
            <Search size={15} className="search-icon" aria-hidden="true" />
            <label htmlFor="global-module-search" className="sr-only">
              Search workspace modules
            </label>
            <input
              ref={searchRef}
              id="global-module-search"
              type="search"
              className="search-input"
              placeholder="Jump to module..."
              value={query}
              onFocus={() => setSearchFocused(true)}
              onChange={(event) => {
                setQuery(event.target.value)
                setSearchFocused(true)
              }}
            />
            {query ? (
              <button
                type="button"
                className="search-clear"
                onClick={() => setQuery('')}
                aria-label="Clear search"
              >
                <X size={14} />
              </button>
            ) : (
              <span className="search-kbd" aria-hidden="true">
                /
              </span>
            )}
          </div>

          {searchFocused ? (
            <div className="search-dropdown" role="region" aria-label="Module quick navigation">
              <div className="popover-header">
                <strong>Quick Navigation</strong>
                <span>{filteredModules.length} modules</span>
              </div>
              <div className="popover-body">
                {filteredModules.length > 0 ? (
                  filteredModules.map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      className="search-result-btn"
                      onClick={() => handleJump(item.id)}
                    >
                      <span>
                        <strong>{item.label}</strong>
                        <small>{item.shortDescription}</small>
                      </span>
                      {item.id === activeNav ? (
                        <StatusBadge variant="neutral" label="Current" />
                      ) : (
                        <ArrowRight size={14} aria-hidden="true" />
                      )}
                    </button>
                  ))
                ) : (
                  <p style={{ margin: '6px 8px', fontSize: '0.8rem', color: 'var(--dp-text-muted)' }}>
                    No workspace module matches “{query}”.
                  </p>
                )}
              </div>
              <div className="popover-note">
                Searches navigation modules only. Live asset search awaits the Data Discovery API.
              </div>
            </div>
          ) : null}
        </div>

        <div className="popover-anchor">
          <button
            type="button"
            className="icon-action-btn"
            aria-label="Notifications"
            aria-expanded={openMenu === 'notifications'}
            onClick={() =>
              setOpenMenu((prev) => (prev === 'notifications' ? null : 'notifications'))
            }
          >
            <Bell size={17} aria-hidden="true" />
            {hasConnectionIssue ? <span className="notification-dot" aria-hidden="true" /> : null}
          </button>

          {openMenu === 'notifications' ? (
            <div className="popover-panel" role="dialog" aria-label="System notifications">
              <div className="popover-header">
                <strong>Notifications</strong>
                <span>Live Checks</span>
              </div>
              <div className="popover-body">
                <div className="notification-item">
                  <span className={`dot ${health.api.state}`} style={{ marginTop: 6 }} />
                  <div>
                    <p>
                      FastAPI Backend:{' '}
                      {health.api.state === 'connected'
                        ? 'Reachable'
                        : health.api.state === 'error'
                          ? 'Unavailable'
                          : 'Checking status'}
                    </p>
                    <span>
                      {health.api.lastChecked
                        ? `Checked at ${health.api.lastChecked}`
                        : 'Pending initial check'}
                    </span>
                  </div>
                </div>
                <div className="notification-item">
                  <span className={`dot ${health.database.state}`} style={{ marginTop: 6 }} />
                  <div>
                    <p>
                      PostgreSQL 16:{' '}
                      {health.database.state === 'connected'
                        ? 'Connected'
                        : health.database.state === 'error'
                          ? 'Disconnected'
                          : 'Checking status'}
                    </p>
                    <span>
                      {health.database.lastChecked
                        ? `Checked at ${health.database.lastChecked}`
                        : 'Pending initial check'}
                    </span>
                  </div>
                </div>
              </div>
              <div className="popover-note">
                Data incident &amp; SLA alerts are visual placeholders until the observability backend
                is added.
              </div>
            </div>
          ) : null}
        </div>

        <div className="popover-anchor">
          <button
            type="button"
            className="profile-btn"
            aria-label="Workspace profile"
            aria-expanded={openMenu === 'profile'}
            onClick={() => setOpenMenu((prev) => (prev === 'profile' ? null : 'profile'))}
          >
            <span className="avatar-circle" aria-hidden="true">
              NX
            </span>
            <span className="profile-label">
              <strong>Team NEXORA</strong>
              <span>PS02 Prototype</span>
            </span>
          </button>

          {openMenu === 'profile' ? (
            <div className="popover-panel" role="dialog" aria-label="Workspace details">
              <div className="popover-header">
                <strong>Team NEXORA</strong>
                <StatusBadge variant="neutral" label="Local Dev" />
              </div>
              <div className="popover-body">
                <div className="profile-meta-list">
                  <div className="profile-meta-row">
                    <span>Track</span>
                    <strong>WCE Hackathon 2027 · PS02</strong>
                  </div>
                  <div className="profile-meta-row">
                    <span>Workspace</span>
                    <strong>DataPulse Prototype</strong>
                  </div>
                  <div className="profile-meta-row">
                    <span>Authentication</span>
                    <strong>Not yet configured</strong>
                  </div>
                </div>
              </div>
              <div className="popover-note">
                Placeholder profile panel. Role-based access control and SSO are planned for a later
                phase.
              </div>
            </div>
          ) : null}
        </div>
      </div>
    </header>
  )
}
