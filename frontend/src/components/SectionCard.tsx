import type { ReactNode } from 'react'

interface SectionCardProps {
  title: string
  subtitle?: string
  badge?: ReactNode
  actions?: ReactNode
  footer?: ReactNode
  children: ReactNode
}

export function SectionCard({
  title,
  subtitle,
  badge,
  actions,
  footer,
  children,
}: SectionCardProps) {
  return (
    <section className="section-card">
      <header className="section-card-header">
        <div className="section-card-titles">
          <div className="section-card-title-row">
            <h2>{title}</h2>
            {badge}
          </div>
          {subtitle ? <p>{subtitle}</p> : null}
        </div>
        {actions ? <div className="section-card-actions">{actions}</div> : null}
      </header>
      <div className="section-card-body">{children}</div>
      {footer ? <footer className="section-card-footer">{footer}</footer> : null}
    </section>
  )
}
