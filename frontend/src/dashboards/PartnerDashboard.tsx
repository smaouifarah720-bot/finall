import { useState, type FormEvent } from 'react'
import { ArrowRight, CalendarDays, Download, FileCheck2, UsersRound } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { attachmentFilename, errorMessage, saveFile } from '../api'
import { requestApi, requestApiResponse } from '../auth'
import { formatDate } from '../locale'
import { decisionLabel, RefreshButton, StaffHeader, StaffPager, StaffState, StatusBadge, useStaffData } from './StaffUI'
import type { Page, PartnerAssignment } from './types'

export function PartnerDashboard() {
  const [page, setPage] = useState(1)
  const { data, loading, error, reload } = useStaffData<Page<PartnerAssignment>>(`/partner/applications/?page=${page}`)
  return <section className="flow-page staff-page">
    <StaffHeader title="Espace partenaire" description="Étudiez les candidatures de votre société et organisez les entretiens."
      actions={<RefreshButton onClick={reload} disabled={loading} />} />
    <StaffState loading={loading && !data} error={error} retry={reload} />
    {data && <article className="flow-card staff-card">
      <div className="staff-card-heading"><div><h2><UsersRound size={20} aria-hidden="true" /> Dossiers reçus</h2><p>{data.count} dossier{data.count === 1 ? '' : 's'} affecté{data.count === 1 ? '' : 's'}</p></div></div>
      {data.results.length ? <div className="staff-table-wrap" tabIndex={0} role="region" aria-label="Candidatures affectées">
        <table className="staff-table">
          <thead><tr><th scope="col">Candidat</th><th scope="col">Domaine</th><th scope="col">Statut</th><th scope="col">Entretien</th><th scope="col">Dossier</th></tr></thead>
          <tbody>{data.results.map(row => <tr key={row.application}>
            <th scope="row">{row.first_name} {row.last_name}<small>{row.partner_name}</small></th>
            <td>{row.domain}</td><td><StatusBadge status={row.application_status} /></td>
            <td>{row.interview?.scheduled_at ? formatDate(row.interview.scheduled_at) : '—'}</td>
            <td><Link className="staff-inline-link" to={`/partenaire/dossiers/${row.application}`} aria-label={`Ouvrir le dossier de ${row.first_name} ${row.last_name}`}>Ouvrir <ArrowRight size={15} aria-hidden="true" /></Link></td>
          </tr>)}</tbody>
        </table>
      </div> : <p className="flow-muted">Aucune candidature ne vous a encore été affectée.</p>}
      {(data.previous || data.next) && <StaffPager page={data} index={page} busy={loading} change={setPage} />}
    </article>}
  </section>
}

function localTime(value: string) {
  const date = new Date(value)
  return new Date(date.getTime() - date.getTimezoneOffset() * 60_000).toISOString().slice(0, 16)
}

export function PartnerApplicationPage() {
  const { id } = useParams()
  return <PartnerApplicationDetails key={id} id={id ?? ''} />
}

function PartnerApplicationDetails({ id }: { id: string }) {
  const { data, loading, error, reload } = useStaffData<PartnerAssignment>(`/partner/applications/${id}/`)
  const [action, setAction] = useState('')
  const [feedback, setFeedback] = useState('')
  const [actionError, setActionError] = useState('')
  const [editing, setEditing] = useState(false)

  async function save(path: string, values: Record<string, unknown>, message: string) {
    setAction('save')
    setFeedback('')
    setActionError('')
    try {
      await requestApi(path, { method: 'POST', data: values })
      setFeedback(message)
      setEditing(false)
      reload()
    } catch (reason) {
      setActionError(errorMessage(reason, 'Cette action n’a pas pu être enregistrée.'))
    } finally {
      setAction('')
    }
  }

  async function downloadCV() {
    setAction('download')
    setActionError('')
    try {
      const { data: blob, headers } = await requestApiResponse<Blob>(`/partner/applications/${id}/documents/cv/`, { responseType: 'blob' })
      saveFile(blob, attachmentFilename(headers['content-disposition'], 'cv-candidat'))
    } catch (reason) {
      setActionError(errorMessage(reason, 'Le CV n’a pas pu être téléchargé.'))
    } finally {
      setAction('')
    }
  }

  function decide(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    void save(`/partner/applications/${id}/decision/`, {
      decision: fields.get('decision'), note: fields.get('note'),
    }, 'Décision enregistrée.')
  }

  function schedule(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const localDate = new Date(String(fields.get('scheduled_at')))
    if (!Number.isFinite(localDate.getTime()) || localDate <= new Date()) {
      setActionError('Choisissez une date et une heure futures.')
      return
    }
    void save('/interviews/', {
      application: Number(id), scheduled_at: localDate.toISOString(), location: fields.get('location'),
    }, 'Créneau enregistré.')
  }

  const interview = data?.interview
  const appointment = interview?.scheduled_at
  const canSchedule = data?.decision === 'accepted' &&
    ['partner_accepted', 'interview_scheduled'].includes(data.application_status)
  const canReportOutcome = interview && appointment && ['scheduled', 'completed'].includes(interview.status)
  const appointmentStarted = Boolean(appointment && new Date(appointment).getTime() <= Date.now())
  const disabled = Boolean(action) || loading

  return <section className="flow-page staff-page">
    <StaffHeader title={data ? `${data.first_name} ${data.last_name}` : 'Dossier candidat'}
      description={data ? `${data.partner_name} · ${data.reference}` : undefined}
      back={{ to: '/partenaire', label: 'Retour aux candidatures' }}
      actions={<RefreshButton onClick={reload} disabled={disabled} />} />
    <StaffState loading={loading && !data} error={error} retry={reload} />
    {feedback && <p className="staff-success" role="status">{feedback}</p>}
    {actionError && <p className="flow-error" role="alert">{actionError}</p>}
    {data && <div className="staff-detail-grid">
      <div className="staff-stack">
        <article className="flow-card staff-card">
          <div className="staff-card-heading"><h2>Fiche candidat</h2><StatusBadge status={data.application_status} /></div>
          <dl className="staff-data">
            <div><dt>Domaine retenu</dt><dd>{data.domain}</dd></div>
            <div><dt>Décision de la société</dt><dd>{decisionLabel(data.decision)}</dd></div>
            {data.assigned_at && <div><dt>Affecté le</dt><dd>{formatDate(data.assigned_at)}</dd></div>}
          </dl>
          {data.decision !== 'pending' && data.note && <p className="staff-notes">{data.note}</p>}
        </article>
        <article className="flow-card staff-card">
          <h2><FileCheck2 size={19} aria-hidden="true" /> Analyse du CV</h2>
          {data.cv_analysis ? <>
            <dl className="staff-data"><div><dt>Score indicatif</dt><dd>{data.cv_analysis.score} / 100</dd></div></dl>
            {data.cv_analysis.skills.length > 0 && <ul className="candidate-skills" aria-label="Compétences détectées">{data.cv_analysis.skills.map(skill => <li key={skill}>{skill}</li>)}</ul>}
          </> : <p className="flow-muted">Aucun résultat d’analyse disponible.</p>}
          {data.cv_available && <button className="flow-button flow-button-secondary" type="button" disabled={disabled} onClick={() => void downloadCV()}><Download size={17} aria-hidden="true" /> Télécharger le CV</button>}
        </article>
      </div>
      <div className="staff-stack">
        {data.decision === 'pending' && ['partner_assignment', 'partner_review'].includes(data.application_status) && <article className="flow-card staff-card">
          <h2>Décision de la société</h2>
          <form className="flow-form compact-form" onSubmit={decide}>
            <label className="flow-field">Décision<select name="decision" defaultValue="" required>
              <option value="" disabled>Sélectionner</option><option value="pending">Mettre en étude</option>
              <option value="accepted">Retenir pour un entretien</option><option value="declined">Refuser la candidature</option>
            </select></label>
            <label className="flow-field">Note interne<textarea name="note" defaultValue={data.note} maxLength={4000} rows={3} /></label>
            <button className="flow-button" disabled={disabled} type="submit">Enregistrer la décision</button>
          </form>
        </article>}
        {(canSchedule || appointment) && <article className="flow-card staff-card">
          <h2><CalendarDays size={19} aria-hidden="true" /> Entretien</h2>
          {appointment && interview && <>
            <dl className="staff-data">
              <div><dt>Créneau</dt><dd>{formatDate(appointment)}</dd></div><div><dt>Lieu ou lien</dt><dd>{interview.location}</dd></div>
              <div><dt>Résultat</dt><dd>{decisionLabel(interview.status)}</dd></div>
            </dl>
            {canSchedule && !editing && <button className="flow-button flow-button-secondary" type="button" onClick={() => setEditing(true)} disabled={disabled}>Déplacer l’entretien</button>}
          </>}
          {canSchedule && (!appointment || editing) && <form className="flow-form compact-form" onSubmit={schedule}>
            <label className="flow-field">Date et heure locales<input type="datetime-local" name="scheduled_at" required defaultValue={appointment ? localTime(appointment) : ''} /></label>
            <label className="flow-field">Lieu ou lien<input name="location" maxLength={240} defaultValue={interview?.location} required /></label>
            <div className="staff-actions"><button className="flow-button" type="submit" disabled={disabled}>Enregistrer le créneau</button>
              {editing && <button className="flow-button flow-button-secondary" type="button" onClick={() => setEditing(false)}>Annuler</button>}
            </div>
          </form>}
        </article>}
        {canReportOutcome && <article className="flow-card staff-card">
          <h2>Résultat de l’entretien</h2>
          {appointmentStarted ? <form className="flow-form compact-form" onSubmit={event => {
            event.preventDefault()
            const fields = new FormData(event.currentTarget)
            void save(`/interviews/${interview.id}/outcome/`, { outcome: fields.get('outcome'), note: fields.get('note') }, 'Résultat enregistré.')
          }}>
            <label className="flow-field">Résultat<select name="outcome" defaultValue="" required>
              <option value="" disabled>Sélectionner</option><option value="favorable">Favorable</option><option value="unfavorable">Défavorable</option>
            </select></label>
            <label className="flow-field">Note interne<textarea name="note" maxLength={4000} rows={3} /></label>
            <button className="flow-button" disabled={disabled} type="submit">Enregistrer le résultat</button>
          </form> : <p className="flow-muted">Le résultat peut être saisi à partir de l’heure planifiée.</p>}
        </article>}
      </div>
    </div>}
  </section>
}
