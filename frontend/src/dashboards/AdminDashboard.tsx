import { BriefcaseBusiness, CreditCard, FileStack, UsersRound } from 'lucide-react'
import { Link } from 'react-router-dom'
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { locale, statusLabel } from '../locale'
import { RefreshButton, StaffHeader, StaffState, useStaffData } from './StaffUI'
import type { StatsOverview } from './types'

const integer = new Intl.NumberFormat(locale.format)
const day = new Intl.DateTimeFormat(locale.format, { day: 'numeric', month: 'short', timeZone: 'UTC' })
const chartDate = (value: string) => day.format(new Date(`${value}T00:00:00Z`))

export default function AdminDashboard() {
  const { data, loading, error, reload } = useStaffData<StatsOverview>('/stats/overview/')
  const metrics = data && [
    { label: 'Dossiers reçus', value: data.total, Icon: FileStack },
    { label: 'Porteurs de projet', value: data.owners, Icon: BriefcaseBusiness },
    { label: 'Candidatures emploi', value: data.employment, Icon: UsersRound },
    { label: 'Comptes ouverts', value: data.accounts_opened, Icon: CreditCard },
  ]
  return <section className="flow-page staff-page">
    <StaffHeader title="Administration" description="Vue d’ensemble des dossiers et des comptes ouverts."
      actions={<>
        <Link className="flow-button" to="/administration/partenaires/nouveau">Ajouter un partenaire</Link>
        <Link className="flow-button flow-button-secondary" to="/banque">Espace banque</Link>
        <RefreshButton onClick={reload} disabled={loading} />
      </>} />
    <StaffState loading={loading && !data} error={error} retry={reload} />
    {data && metrics && <>
      <dl className="admin-kpis">
        {metrics.map(({ label, value, Icon }) => <div className="flow-card admin-kpi" key={label}>
          <span className="flow-icon"><Icon size={19} aria-hidden="true" /></span><dt>{label}</dt><dd>{integer.format(value)}</dd>
        </div>)}
      </dl>
      <div className="admin-charts">
        <article className="flow-card staff-card">
          <h2>Dépôts sur 14 jours</h2>
          <div className="staff-chart" aria-label="Graphique des dossiers déposés par jour">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart accessibilityLayer data={data.daily_submissions} margin={{ top: 12, right: 12, bottom: 6, left: 0 }}>
                <CartesianGrid stroke="#dbe5ec" vertical={false} />
                <XAxis dataKey="date" tickFormatter={chartDate} minTickGap={20} tick={{ fill: '#42596c', fontSize: 12 }} />
                <YAxis allowDecimals={false} width={35} domain={[0, (maximum: number) => Math.max(maximum, 1)]} tick={{ fill: '#42596c', fontSize: 12 }} />
                <Tooltip labelFormatter={label => chartDate(String(label))} />
                <Area type="monotone" dataKey="count" name="Dossiers" stroke="#087565" strokeWidth={3} fill="#bde8df" isAnimationActive={false} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
          <details className="staff-chart-details"><summary>Données par jour</summary>
            <dl className="staff-data">{data.daily_submissions.map(row => <div key={row.date}><dt>{chartDate(row.date)}</dt><dd>{row.count}</dd></div>)}</dl>
          </details>
        </article>
        <article className="flow-card staff-card">
          <h2>Principaux domaines</h2>
          {data.by_domain.length ? <>
            <div className="staff-chart" aria-label="Graphique des principaux domaines des candidats">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart accessibilityLayer layout="vertical" data={data.by_domain.slice(0, 8)} margin={{ top: 12, right: 12, bottom: 6, left: 0 }}>
                  <CartesianGrid stroke="#dbe5ec" horizontal={false} />
                  <XAxis type="number" allowDecimals={false} tick={{ fill: '#42596c', fontSize: 12 }} />
                  <YAxis type="category" dataKey="resume_domain" width={106}
                    tickFormatter={(value: string) => value.length > 15 ? `${value.slice(0, 13)}…` : value} tick={{ fill: '#42596c', fontSize: 12 }} />
                  <Tooltip />
                  <Bar dataKey="count" name="Dossiers" fill="#215273" radius={[0, 5, 5, 0]} isAnimationActive={false} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <details className="staff-chart-details"><summary>Données par domaine</summary>
              <dl className="staff-data">{data.by_domain.map(row => <div key={row.resume_domain}><dt>{row.resume_domain || 'Domaine non renseigné'}</dt><dd>{row.count}</dd></div>)}</dl>
            </details>
          </> : <p className="flow-muted">Aucun dossier reçu.</p>}
        </article>
      </div>
      <article className="flow-card staff-card">
        <h2>Dossiers par statut</h2>
        {data.by_status.length ? <ul className="status-breakdown">{data.by_status.map(row =>
          <li key={row.status}><span>{statusLabel(row.status)}</span><strong>{integer.format(row.count)}</strong></li>)}
        </ul> : <p className="flow-muted">Aucun statut à afficher.</p>}
      </article>
    </>}
  </section>
}
