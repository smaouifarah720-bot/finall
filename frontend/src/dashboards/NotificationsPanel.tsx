import { useEffect, useRef, useState } from 'react'
import { Bell, Check, RefreshCw, X } from 'lucide-react'
import { errorMessage } from '../api'
import { requestApi } from '../auth'
import { formatDate } from '../locale'
import type { CandidateNotification, NotificationPage } from './types'

export function NotificationsPanel() {
  const [open, setOpen] = useState(false)
  const [page, setPage] = useState<NotificationPage | null>(null)
  const [pageIndex, setPageIndex] = useState(1)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [marking, setMarking] = useState<number | null>(null)
  const [revision, setRevision] = useState(0)
  const toggle = useRef<HTMLButtonElement>(null)

  function close() {
    setOpen(false)
    toggle.current?.focus()
  }

  useEffect(() => {
    const controller = new AbortController()
    async function load() {
      setBusy(true)
      setError('')
      try {
        const data = await requestApi<NotificationPage>('/notifications/', {
          signal: controller.signal, params: { page: pageIndex },
        })
        if (!controller.signal.aborted) setPage(data)
      } catch (reason) {
        if (!controller.signal.aborted) setError(errorMessage(reason, 'Impossible de charger les notifications.'))
      } finally {
        if (!controller.signal.aborted) setBusy(false)
      }
    }
    void load()
    const interval = window.setInterval(() => {
      if (!open && document.visibilityState === 'visible') void load()
    }, 30_000)
    return () => {
      controller.abort()
      window.clearInterval(interval)
    }
  }, [pageIndex, revision, open])

  async function markRead(id: number) {
    setMarking(id)
    setError('')
    try {
      const updated = await requestApi<CandidateNotification>(`/notifications/${id}/read/`, { method: 'PATCH' })
      setPage(current => current && ({
        ...current,
        results: current.results.map(item => item.id === id ? updated : item),
        unread_count: Math.max(0, current.unread_count - Number(current.results.some(item => item.id === id && !item.read))),
      }))
    } catch (reason) {
      setError(errorMessage(reason, 'Impossible de marquer la notification comme lue.'))
    } finally {
      setMarking(null)
    }
  }

  const unread = page?.unread_count ?? 0
  return (
    <div className="inbox">
      <button ref={toggle} className="flow-button flow-button-secondary inbox-toggle" type="button" aria-expanded={open} aria-controls={open ? 'candidate-notifications' : undefined} onClick={() => {
        setPageIndex(1)
        setOpen(value => !value)
      }}>
        <Bell size={18} aria-hidden="true" /> Notifications {unread > 0 && <span className="inbox-count" aria-label={`${unread} non lues`}>{unread}</span>}
      </button>
      {open && <section className="flow-card inbox-panel" id="candidate-notifications" aria-labelledby="notifications-title" onKeyDown={event => {
        if (event.key === 'Escape') close()
      }}>
        <div className="panel-heading">
          <h2 id="notifications-title">Notifications</h2>
          <div className="flex gap-2">
            <button className="icon-button" type="button" disabled={busy} onClick={() => setRevision(value => value + 1)} aria-label="Actualiser les notifications"><RefreshCw size={17} aria-hidden="true" /></button>
            <button className="icon-button" type="button" onClick={close} aria-label="Fermer les notifications"><X size={19} aria-hidden="true" /></button>
          </div>
        </div>
        {error && <p className="flow-error" role="alert">{error}</p>}
        {busy && !page && <p role="status">Chargement…</p>}
        {page?.results.length === 0 && <p className="flow-muted">Vous n’avez pas encore de notification.</p>}
        {page && page.results.length > 0 && <ul className="inbox-list" aria-busy={busy}>
          {page.results.map(item => <li key={item.id} data-unread={!item.read}>
            <div>
              <strong>{item.title}</strong>
              <p>{item.message}</p>
              <time dateTime={item.created_at}>{formatDate(item.created_at)}</time>
            </div>
            {!item.read && <button className="icon-button" type="button" aria-label={`Marquer comme lue : ${item.title}`} disabled={marking !== null || busy} onClick={() => void markRead(item.id)}><Check size={18} aria-hidden="true" /></button>}
          </li>)}
        </ul>}
        {page && (page.previous || page.next) && <div className="panel-pagination">
          <button type="button" className="flow-button flow-button-secondary" disabled={!page.previous || busy} onClick={() => setPageIndex(value => value - 1)}>Précédentes</button>
          <button type="button" className="flow-button flow-button-secondary" disabled={!page.next || busy} onClick={() => setPageIndex(value => value + 1)}>Suivantes</button>
        </div>}
      </section>}
    </div>
  )
}
