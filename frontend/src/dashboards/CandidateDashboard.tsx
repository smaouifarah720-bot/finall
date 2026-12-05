import { useEffect, useState } from 'react'
import { ArrowRight, CalendarDays, CreditCard, Download, FileText, RefreshCw, UserRound } from 'lucide-react'
import { Link } from 'react-router-dom'
import { attachmentFilename, errorMessage, httpStatus, saveFile } from '../api'
import { requestApi, requestApiResponse } from '../auth'
import { formatDate, locale, statusLabel } from '../locale'
import { NotificationsPanel } from './NotificationsPanel'
import { StartupProjectForm } from './StartupProjectForm'
import type { CandidateApplication, Page, TimelineEvent, UserProfile } from './types'

function meetingUrl(location: string) {
  try {
    const url = new URL(location)
    return ['https:', 'http:'].includes(url.protocol) ? url.href : null
  } catch {
    return null
  }
}

function exportInterview(reference: string, date: string, location: string) {
  const asUtc = (value: Date) => value.toISOString().replace(/[-:]/g, '').replace(/\.\d+Z$/, 'Z')
  const safeLocation = location.replace(/\\/g, '\\\\').replace(/\r\n|[\r\n]/g, '\\n').replace(/[;,]/g, '\\$&')
  const lines = [
    'BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//baweba//Entretien//FR', 'BEGIN:VEVENT',
    `UID:${reference}@noria.example`, `DTSTAMP:${asUtc(new Date())}`,
    `DTSTART:${asUtc(new Date(date))}`, 'SUMMARY:Entretien baweba', `LOCATION:${safeLocation}`,
    'END:VEVENT', 'END:VCALENDAR',
  ]
  const encoder = new TextEncoder()
  const folded = lines.map(line => {
    const parts = ['']
    let size = 0
    for (const char of line) {
      const bytes = encoder.encode(char).length
      if (size + bytes > 75) { parts.push(' '); size = 1 }
      parts[parts.length - 1] += char
      size += bytes
    }
    return parts.join('\r\n')
  })
  saveFile(new Blob([`${folded.join('\r\n')}\r\n`], { type: 'text/calendar;charset=utf-8' }), 'entretien-baweba.ics')
}

export function CandidateDashboard() {
  const [application, setApplication] = useState<CandidateApplication | null>(null)
  const [profile, setProfile] = useState<UserProfile | null>(null)
  const [revision, setRevision] = useState(0)
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const [downloadError, setDownloadError] = useState('')
  const [downloading, setDownloading] = useState(false)
  const refresh = () => setRevision(value => value + 1)

  useEffect(() => {
    const controller = new AbortController()
    const options = { signal: controller.signal }
    setBusy(true)
    setError('')
    Promise.all([
      requestApi<CandidateApplication>('/applications/mine/', options).catch(reason => {
        if (httpStatus(reason) === 404) return null
        throw reason
      }),
      requestApi<UserProfile>('/auth/me/', options),
    ]).then(([dossier, user]) => {
      if (!controller.signal.aborted) {
        setApplication(dossier)
        setProfile(user)
      }
    }).catch(reason => {
      if (!controller.signal.aborted) setError(errorMessage(reason, 'Impossible de charger votre espace.'))
    }).finally(() => {
      if (!controller.signal.aborted) setBusy(false)
    })
    return () => controller.abort()
  }, [revision])

  useEffect(() => {
    if (application?.status !== 'submitted' || error || busy) return
    const timer = window.setTimeout(() => setRevision(value => value + 1), 6_000)
    return () => window.clearTimeout(timer)
  }, [application?.status, busy, error, revision])

  async function download(field: 'cv' | 'photo') {
    if (!application) return
    setDownloading(true)
    setDownloadError('')
    try {
      const { data, headers } = await requestApiResponse<Blob>(
        `/applications/${application.id}/documents/${field}/`, { responseType: 'blob' },
      )
      saveFile(data, attachmentFilename(headers['content-disposition'], field === 'cv' ? 'mon-cv' : 'ma-photo'))
    } catch {
      setDownloadError('Ce document n’a pas pu être téléchargé.')
    } finally {
      setDownloading(false)
    }
  }

  const interview = application?.interview
  const appointment = interview?.scheduled_at
  const location = interview?.location ?? ''
  const remote = meetingUrl(location)
  const project = application?.startup_project
  const cv = application?.cv_analysis

  return (
    <section className="flow-page candidate-page" aria-labelledby="candidate-title">
      <header className="candidate-heading">
        <div><h1 id="candidate-title">Mon espace candidat</h1>{profile && <p>{profile.first_name ? `Bonjour ${profile.first_name}.` : 'Retrouvez le suivi de votre dossier.'}</p>}</div>
        <div className="candidate-actions">
          <button className="flow-button flow-button-secondary" type="button" disabled={busy} onClick={refresh}><RefreshCw size={17} aria-hidden="true" /> Actualiser</button>
          <NotificationsPanel />
        </div>
      </header>
      {busy && !profile && <p role="status" className="flow-card">Chargement de votre espace…</p>}
      {error && <p className="flow-error" role="alert">{error}</p>}
      {!application && profile && !error && <div className="flow-card candidate-empty">
        <FileText size={24} aria-hidden="true" /><h2>Votre dossier est à créer</h2>
        <p>Déposez votre candidature pour accéder au suivi.</p>
        <Link className="flow-button" to="/candidature">Commencer ma candidature <ArrowRight size={17} aria-hidden="true" /></Link>
      </div>}
      {application && <>
        <div className="candidate-summary flow-card">
          <div><h2>Votre dossier</h2><p className="candidate-reference">Référence <b>{application.reference}</b></p></div>
          <span className="candidate-status" data-status={application.status}>{statusLabel(application.status)}</span>
          {application.status === 'submitted' && <p className="candidate-summary-note">Votre candidature est enregistrée. L’analyse du CV est en cours.</p>}
        </div>
        <div className="candidate-grid">
          <CandidateTimeline key={application.id} application={application} revision={revision} />
          <div className="candidate-side">
            <article className="flow-card candidate-card">
              <h2><UserRound size={19} aria-hidden="true" /> Mon profil</h2>
              {profile && <p><strong>{[profile.first_name, profile.last_name].filter(Boolean).join(' ') || 'Candidat'}</strong><br />{profile.email}</p>}
              <p>{application.profile_type === 'owner' ? 'Porteur de projet' : 'En recherche d’emploi'}</p>
              <div className="candidate-divider" />
              <h3>Analyse du CV</h3>
              {cv ? <>
                <p>Domaine <strong>{application.resume_domain}</strong></p>
                <div className="candidate-score"><label htmlFor="cv-score">Score indicatif</label><strong>{cv.score} / 100</strong></div>
                <meter id="cv-score" min={0} max={100} value={cv.score}>{cv.score} sur 100</meter>
                {cv.skills.length > 0 && <ul className="candidate-skills" aria-label="Compétences détectées">{cv.skills.map(skill => <li key={skill}>{skill}</li>)}</ul>}
              </> : <p className="flow-muted">{application.status === 'submitted' ? 'Analyse en cours.' : 'Aucun résultat d’analyse disponible.'}</p>}
              <div className="candidate-file-actions">
                <button type="button" className="flow-button flow-button-secondary" disabled={downloading} onClick={() => void download('cv')}><Download size={16} aria-hidden="true" /> CV</button>
                <button type="button" className="flow-button flow-button-secondary" disabled={downloading} onClick={() => void download('photo')}><Download size={16} aria-hidden="true" /> Photo</button>
              </div>
              {downloadError && <p className="flow-error" role="alert">{downloadError}</p>}
            </article>
            {application.profile_type === 'other' && <article className="flow-card candidate-card">
              <h2><CalendarDays size={19} aria-hidden="true" /> Entretien</h2>
              {appointment ? <>
                {interview.partner_name && <p><strong>{interview.partner_name}</strong></p>}
                <p><time dateTime={appointment}>{formatDate(appointment)}</time></p>
                {remote ? <a href={remote} rel="noreferrer" target="_blank">Ouvrir le lien de l’entretien</a> : location && <p>{location}</p>}
                {interview.status === 'scheduled' && <button className="flow-button flow-button-secondary" type="button" onClick={() => exportInterview(application.reference, appointment, location)}>Ajouter à mon calendrier</button>}
                {interview.status === 'favorable' && <p>Résultat favorable</p>}
                {interview.status === 'unfavorable' && <p>Résultat défavorable</p>}
              </> : <p className="flow-muted">La société partenaire vous proposera un créneau si elle retient votre dossier.</p>}
            </article>}
            {application.account && <article className="flow-card candidate-card">
              <h2><CreditCard size={19} aria-hidden="true" /> Compte de démonstration</h2>
              <p className="candidate-reference"><b>{application.account.account_reference}</b></p>
              {application.account.opened_at && <p>Ouvert le {formatDate(application.account.opened_at)}</p>}
            </article>}
          </div>
        </div>
        {application.profile_type === 'owner' && <article className="flow-card candidate-card candidate-project">
          <h2>Mon projet startup</h2>
          {project ? <div>
            <h3>{project.name}</h3><p>{project.sector}</p>
            <p>{project.description}</p>
            <p>Montant demandé <strong>{new Intl.NumberFormat(locale.format, { minimumFractionDigits: 2 }).format(Number(project.requested_amount))}</strong></p>
            <p>Score du dossier <strong>{project.score} / 100</strong></p>
          </div> : application.status === 'analyzed' ? <StartupProjectForm application={application.id} onSaved={refresh} />
            : <p className="flow-muted">Vous pourrez déposer votre projet après validation du CV.</p>}
        </article>}
      </>}
    </section>
  )
}

function CandidateTimeline({ application, revision }: { application: CandidateApplication; revision: number }) {
  const [page, setPage] = useState<Page<TimelineEvent> | null>(null)
  const [pageNumber, setPageNumber] = useState(1)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  useEffect(() => {
    const controller = new AbortController()
    setError('')
    setLoading(true)
    requestApi<Page<TimelineEvent>>(`/applications/${application.id}/timeline/`, {
      signal: controller.signal, params: { page: pageNumber },
    }).then(result => {
      if (!controller.signal.aborted) setPage(result)
    }).catch(reason => {
      if (!controller.signal.aborted) setError(errorMessage(reason, 'Impossible de charger l’historique.'))
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false)
    })
    return () => controller.abort()
  }, [application.id, application.status, pageNumber, revision])

  return (
    <article className="flow-card candidate-card">
      <h2>Historique du dossier</h2>
      {error && <p className="flow-error" role="alert">{error}</p>}
      {loading && !page && <p role="status">Chargement de l’historique…</p>}
      {page?.count === 0 && <p className="flow-muted">Aucune étape enregistrée.</p>}
      {page && page.results.length > 0 && <ol className="candidate-timeline" aria-busy={loading}>
        {page.results.map((event, index) => <li key={`${event.created_at}-${index}`} aria-current={event.new_status === application.status && index === page.results.length - 1 && !page.next ? 'step' : undefined}>
          <strong>{statusLabel(event.new_status)}</strong>
          <time dateTime={event.created_at}>{formatDate(event.created_at)}</time>
        </li>)}
      </ol>}
      {page && (page.previous || page.next) && <div className="panel-pagination">
        <button className="flow-button flow-button-secondary" type="button" disabled={!page.previous || loading} onClick={() => setPageNumber(number => number - 1)}>Précédentes</button>
        <button className="flow-button flow-button-secondary" type="button" disabled={!page.next || loading} onClick={() => setPageNumber(number => number + 1)}>Suivantes</button>
      </div>}
    </article>
  )
}
