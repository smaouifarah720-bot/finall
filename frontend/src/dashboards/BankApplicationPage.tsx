import { useState, type FormEvent } from 'react'
import { Download, FileCheck2 } from 'lucide-react'
import { useParams } from 'react-router-dom'
import { errorMessage, saveFile } from '../api'
import { requestApi } from '../auth'
import { formatDate, statusLabel } from '../locale'
import { domains, formatAmount } from './BankDashboard'
import { decisionLabel, RefreshButton, StaffHeader, StaffPager, StaffState, StatusBadge, useStaffData } from './StaffUI'
import type { BankApplication, BankPartner, Page } from './types'

type BankAction = 'validate' | 'assign' | 'credit-decision'

export function BankApplicationPage() {
  const { id } = useParams()
  return <BankApplicationDetails key={id} id={id ?? ''} />
}

function BankApplicationDetails({ id }: { id: string }) {
  const { data, loading, error, reload, setData } = useStaffData<BankApplication>(`/bank/applications/${id}/`)
  const [busy, setBusy] = useState(false)
  const [downloadBusy, setDownloadBusy] = useState(false)
  const [feedback, setFeedback] = useState('')
  const [actionError, setActionError] = useState('')

  async function action(kind: BankAction, values: Record<string, unknown>) {
    setBusy(true)
    setFeedback('')
    setActionError('')
    try {
      const result = await requestApi<BankApplication>(`/bank/applications/${id}/${kind}/`, { method: 'POST', data: values })
      setData(result)
      setFeedback(kind === 'validate' && result.status === 'bank_pending'
        ? 'Dossier validé. Aucune société ne correspond au domaine. Vous pouvez en sélectionner une.'
        : kind === 'assign' ? 'Affectation enregistrée.' : kind === 'credit-decision' ? 'Décision de crédit enregistrée.' : 'Dossier validé.')
    } catch (reason) {
      setActionError(errorMessage(reason, 'Cette action n’a pas pu être enregistrée.'))
    } finally {
      setBusy(false)
    }
  }

  async function download(type: 'cv' | 'photo', filename: string) {
    setActionError('')
    setDownloadBusy(true)
    try {
      const file = await requestApi<Blob>(`/admin/applications/${id}/documents/${type}/`, { responseType: 'blob' })
      saveFile(file, filename)
    } catch (reason) {
      setActionError(errorMessage(reason, 'Impossible de télécharger la pièce.'))
    } finally {
      setDownloadBusy(false)
    }
  }

  const project = data?.startup_project
  const canValidate = data ? data.status === 'review' || (data.status === 'analyzed' && data.profile_type === 'other') : false
  const canAssign = data?.profile_type === 'other' && data.partner_decision === 'pending' &&
    ['bank_pending', 'partner_assignment', 'partner_review'].includes(data.status)
  const canDecide = data?.credit_decision === 'pending' && project &&
    ['owner_assessment', 'owner_credit'].includes(data.status)

  return <section className="flow-page staff-page">
    <StaffHeader title={data ? `${data.first_name} ${data.last_name}` : 'Détail du dossier'}
      description={data ? `Dossier ${data.profile_type === 'owner' ? 'startup' : 'emploi'} · ${data.reference}` : undefined}
      back={{ to: '/banque', label: 'Retour aux dossiers' }} actions={<RefreshButton onClick={reload} disabled={loading || busy} />}
    />
    <StaffState loading={loading && !data} error={error} retry={reload} />
    {feedback && <p className="staff-success" role="status">{feedback}</p>}
    {actionError && <p className="flow-error" role="alert">{actionError}</p>}
    {data && <div className="staff-detail-grid">
      <div className="staff-stack">
        <article className="flow-card staff-card">
          <div className="staff-card-heading"><h2>Dossier candidat</h2><StatusBadge status={data.status} /></div>
          <dl className="staff-data">
            <div><dt>CIN</dt><dd>{data.cin || '—'}</dd></div>
            <div><dt>E-mail</dt><dd>{data.email || '—'}</dd></div>
            <div><dt>Domaine retenu</dt><dd>{data.resume_domain}</dd></div>
            <div><dt>Société partenaire</dt><dd>{data.partner_name || '—'}</dd></div>
            {data.partner_name && <div><dt>Décision partenaire</dt><dd>{decisionLabel(data.partner_decision)}</dd></div>}
            {data.interview_at && <div><dt>Entretien</dt><dd>{formatDate(data.interview_at)} · {decisionLabel(data.interview_status)}</dd></div>}
            {data.interview_location && <div><dt>Lieu ou lien</dt><dd>{data.interview_location}</dd></div>}
            {data.account_reference && <div><dt>Compte simulé</dt><dd>{data.account_reference}</dd></div>}
            {data.account_opened_at && <div><dt>Compte ouvert le</dt><dd>{formatDate(data.account_opened_at)}</dd></div>}
          </dl>
          {(data.cv_name || data.photo_name) && <div className="staff-actions">
            {data.cv_name && <button className="flow-button flow-button-secondary" type="button" disabled={downloadBusy} onClick={() => void download('cv', data.cv_name)}><Download size={17} aria-hidden="true" /> Télécharger le CV</button>}
            {data.photo_name && <button className="flow-button flow-button-secondary" type="button" disabled={downloadBusy} onClick={() => void download('photo', data.photo_name)}><Download size={17} aria-hidden="true" /> Télécharger la photo</button>}
          </div>}
        </article>
        <article className="flow-card staff-card">
          <h2><FileCheck2 size={19} aria-hidden="true" /> Analyse du CV</h2>
          {data.cv_analysis ? <>
            <dl className="staff-data"><div><dt>Domaine détecté</dt><dd>{data.cv_analysis.domain}</dd></div><div><dt>Score indicatif</dt><dd>{data.cv_analysis.score} / 100</dd></div></dl>
            {data.cv_analysis.skills.length > 0 && <ul className="candidate-skills" aria-label="Compétences détectées">{data.cv_analysis.skills.map(skill => <li key={skill}>{skill}</li>)}</ul>}
          </> : <p className="flow-muted">Aucune analyse disponible.</p>}
        </article>
        {data.profile_type === 'owner' && <article className="flow-card staff-card">
          <h2>Projet startup</h2>
          {project ? <>
            <dl className="staff-data">
              <div><dt>Projet</dt><dd>{project.name}</dd></div><div><dt>Secteur</dt><dd>{project.sector}</dd></div>
              <div><dt>Montant demandé</dt><dd>{formatAmount(project.requested_amount)}</dd></div>
              <div><dt>Score de complétude</dt><dd>{project.score} / 100</dd></div>
              <div><dt>Décision</dt><dd>{decisionLabel(data.credit_decision)}</dd></div>
            </dl><p className="staff-notes">{project.description}</p>
          </> : <p className="flow-muted">Aucun projet déposé.</p>}
        </article>}
      </div>
      <div className="staff-stack">
        {canValidate && <article className="flow-card staff-card">
          <h2>Validation bancaire</h2>
          <p className="flow-muted">{data.profile_type === 'other' ? 'La validation lance une recherche de société dans le domaine choisi.' : 'Confirmez le domaine pour permettre le dépôt du projet startup.'}</p>
          <form className="flow-form compact-form" onSubmit={event => {
            event.preventDefault()
            const domain = new FormData(event.currentTarget).get('domain')
            void action('validate', domain ? { domain } : {})
          }}>
            <label className="flow-field">Domaine confirmé<select key={data.status} name="domain" required={data.status === 'review'} defaultValue={domains.includes(data.resume_domain) ? data.resume_domain : ''}>
              <option value="">Choisir un domaine</option>
              {domains.map(domain => <option key={domain}>{domain}</option>)}
            </select></label>
            <button className="flow-button" type="submit" disabled={busy || loading}>Valider le dossier</button>
          </form>
        </article>}
        {canAssign && <AssignmentForm disabled={busy || loading} current={data.partner_name} onSave={partner => void action('assign', partner ? { partner_id: partner } : {})} />}
        {canDecide && <article className="flow-card staff-card">
          <h2>Décision de crédit</h2>
          <form className="flow-form compact-form" onSubmit={event => {
            event.preventDefault()
            const values = new FormData(event.currentTarget)
            void action('credit-decision', { decision: values.get('decision'), note: values.get('note') })
          }}>
            <label className="flow-field">Décision<select name="decision" defaultValue="" required>
              <option value="" disabled>Sélectionner</option><option value="approved">Accorder le crédit</option><option value="declined">Refuser le crédit</option>
            </select></label>
            <label className="flow-field">Note interne<textarea name="note" rows={3} maxLength={4000} /></label>
            <button className="flow-button" type="submit" disabled={busy || loading}>Enregistrer la décision</button>
          </form>
        </article>}
        <article className="flow-card staff-card">
          <h2>Historique</h2>
          {data.events.length ? <ol className="candidate-timeline">{data.events.map((event, index) => <li key={`${event.created_at}-${index}`}>
            <strong>{statusLabel(event.new_status)}</strong><time dateTime={event.created_at}>{formatDate(event.created_at)}</time>
            {event.note && <p className="staff-notes">{event.note}</p>}
          </li>)}</ol> : <p className="flow-muted">Aucun changement de statut enregistré.</p>}
        </article>
      </div>
    </div>}
  </section>
}

function AssignmentForm({ disabled, current, onSave }: { disabled: boolean; current: string; onSave: (partner: number | null) => void }) {
  const [page, setPage] = useState(1)
  const { data, loading, error, reload } = useStaffData<Page<BankPartner>>(`/bank/partners/?page=${page}`)
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const value = new FormData(event.currentTarget).get('partner_id')
    onSave(value ? Number(value) : null)
  }
  return <article className="flow-card staff-card">
    <h2>{current ? 'Modifier l’affectation' : 'Affecter une société'}</h2>
    {current && <p className="flow-muted">Société actuelle <strong>{current}</strong></p>}
    <StaffState loading={loading && !data} error={error} retry={reload} />
    <form className="flow-form compact-form" onSubmit={submit}>
      <label className="flow-field">Société partenaire<select name="partner_id" key={page} defaultValue="" disabled={loading || disabled}>
        <option value="">Affectation automatique par domaine</option>
        {data?.results.map(partner => <option key={partner.id} value={partner.id}>{partner.name}{partner.domain ? ` · ${partner.domain}` : ''}</option>)}
      </select></label>
      <button className="flow-button" type="submit" disabled={disabled || loading}>Enregistrer l’affectation</button>
    </form>
    {data && (data.previous || data.next) && <StaffPager page={data} index={page} busy={loading || disabled} change={setPage} />}
  </article>
}
