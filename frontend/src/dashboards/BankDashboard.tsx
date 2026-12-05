import type { FormEvent } from 'react'
import { ArrowRight, BarChart3, Filter } from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import { formatDate, locale, workflowLabels } from '../locale'
import { decisionLabel, RefreshButton, StaffHeader, StaffPager, StaffState, StatusBadge, useStaffData } from './StaffUI'
import type { BankApplicationRow, Page, RankedProject } from './types'

export const domains = ['Finance', 'Informatique', 'Ingénierie', 'Santé', 'Commerce', 'Autre']
const number = new Intl.NumberFormat(locale.format, { minimumFractionDigits: 2, maximumFractionDigits: 2 })

export const formatAmount = (value: string) => number.format(Number(value))

function pageNumber(params: URLSearchParams) {
  const value = Number(params.get('page') ?? '1')
  return Number.isSafeInteger(value) && value > 0 ? value : 1
}

export function BankDashboard({ admin }: { admin: boolean }) {
  const [params, setParams] = useSearchParams()
  const { data, error, loading, reload } = useStaffData<Page<BankApplicationRow>>(`/bank/applications/?${params}`)

  function filter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const applied = new URLSearchParams()
    for (const [name, value] of new FormData(event.currentTarget)) if (value) applied.set(name, String(value))
    setParams(applied)
  }

  const field = (key: string) => params.get(key) ?? ''
  const filterValues = ['status', 'domain', 'partner', 'min_score', 'max_score'].map(field)
  const filterKey = JSON.stringify(filterValues)
  return <section className="flow-page staff-page">
    <StaffHeader title="Espace banque" description="Validez les dossiers, orientez les candidatures et instruisez les demandes de crédit."
      actions={<>
        {admin && <Link className="flow-button flow-button-secondary" to="/administration">Administration</Link>}
        <Link className="flow-button" to="/banque/classement"><BarChart3 size={17} aria-hidden="true" /> Classement startup</Link>
      </>}
    />
    <form key={filterKey} className="flow-card staff-filter" onSubmit={filter} aria-label="Filtres des dossiers">
      <label className="flow-field">Statut<select name="status" defaultValue={field('status')}>
        <option value="">Tous les statuts</option>
        {Object.entries(workflowLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </select></label>
      <label className="flow-field">Domaine<select name="domain" defaultValue={field('domain')}>
        <option value="">Tous les domaines</option>
        {[...domains, 'À vérifier'].map(domain => <option key={domain}>{domain}</option>)}
      </select></label>
      <label className="flow-field">Partenaire<input name="partner" maxLength={160} defaultValue={field('partner')} placeholder="Nom de la société" /></label>
      <label className="flow-field">Score CV min.<input name="min_score" type="number" min={0} max={100} defaultValue={field('min_score')} placeholder="0" /></label>
      <label className="flow-field">Score CV max.<input name="max_score" type="number" min={0} max={100} defaultValue={field('max_score')} placeholder="100" /></label>
      <div className="staff-actions">
        <button className="flow-button" type="submit"><Filter size={16} aria-hidden="true" /> Filtrer</button>
        {filterValues.some(Boolean) && <button className="flow-button flow-button-secondary" type="button" onClick={() => setParams({})}>Réinitialiser</button>}
      </div>
    </form>
    <StaffState loading={loading && !data} error={error} retry={reload} />
    {data && <article className="flow-card staff-card">
      <div className="staff-card-heading"><div><h2>Dossiers candidats</h2><p>{data.count} dossier{data.count === 1 ? '' : 's'}</p></div>
        <RefreshButton onClick={reload} disabled={loading} />
      </div>
      {data.results.length === 0 ? <p className="flow-muted">Aucun dossier ne correspond aux filtres.</p> :
        <div className="staff-table-wrap" tabIndex={0} role="region" aria-label="Liste des dossiers candidats">
          <table className="staff-table">
            <thead><tr><th scope="col">Candidat</th><th scope="col">Domaine</th><th scope="col">Score CV</th><th scope="col">Statut</th><th scope="col">Dépôt</th><th scope="col">Dossier</th></tr></thead>
            <tbody>{data.results.map(row => <tr key={row.id}>
              <th scope="row">{row.first_name} {row.last_name}<small>{row.profile_type === 'owner' ? 'Startup' : 'Emploi'}</small></th>
              <td>{row.resume_domain}</td><td>{row.cv_score === null ? '—' : `${row.cv_score} / 100`}</td>
              <td><StatusBadge status={row.status} /></td>
              <td><time dateTime={row.created_at}>{formatDate(row.created_at)}</time></td>
              <td><Link className="staff-inline-link" to={`/banque/dossiers/${row.id}`} aria-label={`Ouvrir le dossier de ${row.first_name} ${row.last_name}`}>Ouvrir <ArrowRight size={15} aria-hidden="true" /></Link></td>
            </tr>)}</tbody>
          </table>
        </div>}
      {(data.previous || data.next) && <StaffPager page={data} index={pageNumber(params)} busy={loading} change={index => {
        const next = new URLSearchParams(params)
        next.set('page', String(index))
        setParams(next)
      }} />}
    </article>}
  </section>
}

export function BankRanking() {
  const [params, setParams] = useSearchParams()
  const index = pageNumber(params)
  const { data, loading, error, reload } = useStaffData<Page<RankedProject>>(`/bank/owners/ranking/?page=${index}`)
  return <section className="flow-page staff-page">
    <StaffHeader title="Classement startup" description="Projets triés par score de complétude du dossier."
      back={{ to: '/banque', label: 'Retour aux dossiers' }} actions={<RefreshButton onClick={reload} disabled={loading} />} />
    <StaffState loading={loading && !data} error={error} retry={reload} />
    {data && <article className="flow-card staff-card">
      {data.results.length === 0 ? <p className="flow-muted">Aucun projet évalué.</p> :
        <div className="staff-table-wrap" tabIndex={0} role="region" aria-label="Classement des projets">
          <table className="staff-table">
            <thead><tr><th scope="col">Rang</th><th scope="col">Projet</th><th scope="col">Montant demandé</th><th scope="col">Score</th><th scope="col">Décision</th><th scope="col">Dossier</th></tr></thead>
            <tbody>{data.results.map(row => <tr key={row.application}>
              <td><span className="rank-chip">{row.rank}</span></td>
              <th scope="row">{row.project_name}<small>{row.sector}</small></th>
              <td>{formatAmount(row.requested_amount)}</td><td>{row.score} / 100</td>
              <td>{decisionLabel(row.decision)}</td>
              <td><Link className="staff-inline-link" to={`/banque/dossiers/${row.application}`} aria-label={`Ouvrir le projet ${row.project_name}`}>Ouvrir <ArrowRight size={15} aria-hidden="true" /></Link></td>
            </tr>)}</tbody>
          </table>
        </div>}
      {(data.previous || data.next) && <StaffPager page={data} index={index} busy={loading} change={page => setParams({ page: String(page) })} />}
    </article>}
  </section>
}
