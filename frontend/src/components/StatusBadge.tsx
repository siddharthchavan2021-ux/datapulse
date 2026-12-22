export type StatusBadgeVariant = 'success' | 'error' | 'checking' | 'placeholder' | 'neutral'

interface StatusBadgeProps {
  variant: StatusBadgeVariant
  label: string
}

export function StatusBadge({ variant, label }: StatusBadgeProps) {
  return (
    <span className={`status-badge ${variant}`}>
      <span className="status-badge-dot" aria-hidden="true" />
      {label}
    </span>
  )
}
