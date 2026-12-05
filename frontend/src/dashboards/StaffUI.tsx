import { useEffect, useState, type ReactNode } from 'react'
import { ArrowLeft, ChevronLeft, ChevronRight, RefreshCw } from 'lucide-react'
import { Link } from 'react-router-dom'
import { errorMessage } from '../api'
import { requestApi } from '../auth'
import { statusLabel } from '../locale'
import type { Page } from './types'

export function useStaffData<T>(path: string) {
  const [revision, setRevision] = useState(0)
  const [result, setResult] = useState<{ path: string; data: T | null; loading: boolean; error: string }>({
    path, data: null, loading: true, error: '',
  })
  useEffect(() => {
    const controller = new AbortController()
    setResult(current => ({ path, data: current.path === path ? current.data : null, loading: true, error: '' }))
    requestApi<T>(path, { signal: controller.signal }).then(data => {
      if (!controller.signal.aborted) setResult({ path, data, loading: false, error: '' })
    }).catch(reason => {
      if (!controller.signal.aborted) {
        setResult(current => ({ ...current, loading: false, error: errorMessage(reason, 'Impossible de charger ces informations.') }))
      }
    })
    return () => controller.abort()
  }, [path, revision])
  return {
    data: result.path === path ? result.data : null,
    loading: result.path !== path || result.loading,
    error: result.path === path ? result.error : '',
    reload: () => setRevision(value => value + 1),
    setData: (data: T) => setResult({ path, data, loading: false, error: '' }),
  }
}

export function StaffHeader({ title, description, back, actions }: {
  title: string
  description?: string
  back?: { to: string; label: string }
  actions?: ReactNode
}) {
  return <header className="staff-header">
    <div>{back && <Link className="staff-back" to={back.to}><ArrowLeft size={16} aria-hidden="true" /> {back.label}</Link>}
      <h1>{title}</h1>{description && <p>{description}</p>}
    </div>
    {actions && <div className="staff-actions">{actions}</div>}
  </header>
}

export function RefreshButton({ onClick, disabled }: { onClick: () => void; disabled: boolean }) {
  return <button className="flow-button flow-button-secondary" type="button" onClick={onClick} disabled={disabled}><RefreshCw size={16} aria-hidden="true" /> Actualiser</button>
}

export function StaffState({ loading, error, retry }: { loading: boolean; error: string; retry: () => void }) {
  if (!loading && !error) return null
  return loading ? <div className="flow-card"><p role="status">Chargement…</p></div> : <div className="flow-card staff-feedback">
    <p className="flow-error" role="alert">{error}</p>
    <button className="flow-button flow-button-secondary" type="button" onClick={retry}>Réessayer</button>
  </div>
}

export function StaffPager({ page, index, busy, change }: { page: Page<unknown>; index: number; busy: boolean; change: (index: number) => void }) {
  return <nav className="staff-pagination" aria-label="Pagination">
    <button className="flow-button flow-button-secondary" type="button" disabled={!page.previous || busy} onClick={() => change(index - 1)}><ChevronLeft size={15} aria-hidden="true" /> Précédente</button>
    <span>Page {index} · {page.count} résultat{page.count === 1 ? '' : 's'}</span>
    <button className="flow-button flow-button-secondary" type="button" disabled={!page.next || busy} onClick={() => change(index + 1)}>Suivante <ChevronRight size={15} aria-hidden="true" /></button>
  </nav>
}

export function StatusBadge({ status }: { status: string }) {
  return <span className="candidate-status" data-status={status}>{statusLabel(status)}</span>
}

const decisionLabels: Record<string, string> = {
  pending: 'En attente', approved: 'Crédit accordé', accepted: 'Candidature retenue',
  declined: 'Refusé', scheduled: 'Planifié', completed: 'Réalisé',
  favorable: 'Favorable', unfavorable: 'Défavorable', not_scheduled: 'À planifier',
  created: 'Compte créé', not_started: 'Non ouvert', opening: 'Ouverture en cours',
}

export function decisionLabel(value: string) {
  return decisionLabels[value] ?? value
}
