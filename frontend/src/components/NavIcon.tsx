import {
  Activity,
  Database,
  GitBranch,
  Layers,
  LayoutDashboard,
  Scale,
  SearchCheck,
  ShieldCheck,
} from 'lucide-react'
import type { NavId } from '../types/dashboard'

interface NavIconProps {
  id: NavId
  size?: number
}

export function NavIcon({ id, size = 18 }: NavIconProps) {
  switch (id) {
    case 'overview':
      return <LayoutDashboard size={size} aria-hidden="true" />
    case 'scenarios':
      return <Layers size={size} aria-hidden="true" />
    case 'discovery':
      return <Database size={size} aria-hidden="true" />
    case 'lineage':
      return <GitBranch size={size} aria-hidden="true" />
    case 'observability':
      return <Activity size={size} aria-hidden="true" />
    case 'rca':
      return <SearchCheck size={size} aria-hidden="true" />
    case 'trust':
      return <ShieldCheck size={size} aria-hidden="true" />
    case 'governance':
      return <Scale size={size} aria-hidden="true" />
  }
}
