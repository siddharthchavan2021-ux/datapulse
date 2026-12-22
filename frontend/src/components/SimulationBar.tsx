import { useState } from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  FlaskConical,
  Play,
  RotateCcw,
  ShieldCheck,
} from 'lucide-react'
import {
  runFailureSimulation,
  runNormalSimulation,
  runRecoverSimulation,
  runResetSimulation,
} from '../services/api'
import type { FailureScenario, SimulationStatus } from '../types/operations'
import { StatusBadge } from './StatusBadge'
import type { StatusBadgeVariant } from './StatusBadge'

interface SimulationBarProps {
  status: SimulationStatus | null
  onChanged: (message: string) => void
  onOpenIncident: (incidentCode: string) => void
}

function modeBadge(mode: string): { variant: StatusBadgeVariant; label: string } {
  switch (mode) {
    case 'normal':
      return { variant: 'success', label: 'Normal Operation' }
    case 'recovered':
      return { variant: 'success', label: 'Recovered' }
    case 'business_decline':
      return { variant: 'checking', label: 'Business Decline' }
    case 'source_unavailable':
      return { variant: 'checking', label: 'Source Unavailable' }
    case 'pipeline_failure':
      return { variant: 'error', label: 'Pipeline Failure' }
    default:
      return { variant: 'neutral', label: mode }
  }
}

export function SimulationBar({ status, onChanged, onOpenIncident }: SimulationBarProps) {
  const [scenario, setScenario] = useState<FailureScenario>('pipeline_failure')
  const [busy, setBusy] = useState(false)
  const [confirmReset, setConfirmReset] = useState(false)
  const [feedback, setFeedback] = useState<{ tone: 'ok' | 'err'; text: string } | null>(null)

  async function execute(action: () => Promise<{ message: string }>) {
    setBusy(true)
    setFeedback(null)
    try {
      const result = await action()
      setFeedback({ tone: 'ok', text: result.message })
      setConfirmReset(false)
      onChanged(result.message)
    } catch (err: unknown) {
      setFeedback({
        tone: 'err',
        text: err instanceof Error ? err.message : 'Simulation action failed.',
      })
    } finally {
      setBusy(false)
    }
  }

  const badge = modeBadge(status?.mode ?? 'pipeline_failure')

  return (
    <div className="sim-bar" role="region" aria-label="Interactive incident simulation controls">
      <div className="sim-bar-status">
        <FlaskConical size={15} className="sim-icon" aria-hidden="true" />
        <span className="sim-label">DEMO SIMULATOR</span>
        <StatusBadge variant={badge.variant} label={badge.label} />
        {status?.active_batch_id ? (
          <code className="sim-batch">{status.active_batch_id}</code>
        ) : null}
        {status?.active_incident_code ? (
          <button
            type="button"
            className="sim-inc-link"
            onClick={() => onOpenIncident(status.active_incident_code!)}
          >
            {status.active_incident_code}
          </button>
        ) : null}
      </div>

      <div className="sim-bar-controls">
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          disabled={busy}
          onClick={() => void execute(() => runNormalSimulation())}
        >
          <CheckCircle2 size={13} aria-hidden="true" />
          Normal
        </button>

        <div className="sim-failure-group">
          <label htmlFor="sim-scenario-select" className="sr-only">
            Failure simulation scenario
          </label>
          <select
            id="sim-scenario-select"
            className="sim-select"
            value={scenario}
            disabled={busy}
            onChange={(e) => setScenario(e.target.value as FailureScenario)}
          >
            <option value="pipeline_failure">Pipeline Failure</option>
            <option value="business_decline">Business Decline</option>
            <option value="source_unavailable">Source Unavailable</option>
          </select>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            disabled={busy}
            onClick={() => void execute(() => runFailureSimulation(scenario))}
          >
            <AlertTriangle size={13} aria-hidden="true" />
            Simulate
          </button>
        </div>

        <button
          type="button"
          className="btn gov-btn-approve btn-sm"
          disabled={busy}
          onClick={() => void execute(() => runRecoverSimulation())}
        >
          <ShieldCheck size={13} aria-hidden="true" />
          Recover
        </button>

        {confirmReset ? (
          <span className="sim-confirm-wrap">
            <button
              type="button"
              className="btn btn-primary btn-sm"
              disabled={busy}
              onClick={() => void execute(() => runResetSimulation(true))}
            >
              <Play size={12} aria-hidden="true" />
              Confirm Reset
            </button>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              disabled={busy}
              onClick={() => setConfirmReset(false)}
            >
              Cancel
            </button>
          </span>
        ) : (
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            disabled={busy}
            onClick={() => setConfirmReset(true)}
          >
            <RotateCcw size={13} aria-hidden="true" />
            Reset Demo
          </button>
        )}
      </div>

      {feedback ? (
        <div
          className={`sim-feedback ${feedback.tone}`}
          role={feedback.tone === 'err' ? 'alert' : 'status'}
        >
          {feedback.text}
        </div>
      ) : null}
    </div>
  )
}
