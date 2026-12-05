import { lazy, Suspense, useEffect, useRef, useState, type ReactNode } from 'react'
import { LayoutDashboard, LogOut } from 'lucide-react'
import { Link, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { ApplicationForm } from './ApplicationForm'
import { AuthPage } from './AuthPage'
import { Welcome } from './Welcome'
import { endSession, readSession, watchSession, workspacePath, type Session } from './auth'
import { CandidateDashboard } from './dashboards/CandidateDashboard'
import { BankDashboard, BankRanking } from './dashboards/BankDashboard'
import { BankApplicationPage } from './dashboards/BankApplicationPage'
import { PartnerApplicationPage, PartnerDashboard } from './dashboards/PartnerDashboard'
import { PartnerCreateForm } from './dashboards/PartnerCreateForm'
import type { AuthRole } from './dashboards/types'
import { navigation } from './locale'

const AdminDashboard = lazy(() => import('./dashboards/AdminDashboard'))

function Protected({ session, roles, children }: { session: Session | null; roles: AuthRole[]; children: ReactNode }) {
  if (!session) return <Navigate replace to="/connexion" />
  if (!roles.includes(session.role)) return <Navigate replace to={workspacePath(session.role)} />
  return children
}

export default function App() {
  const [session, setSession] = useState(readSession)
  const main = useRef<HTMLElement>(null)
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const workspace = session ? workspacePath(session.role) : '/connexion'

  useEffect(() => watchSession(() => setSession(readSession())), [])
  useEffect(() => {
    window.scrollTo({ top: 0 })
    main.current?.focus()
  }, [pathname])

  function logout() {
    void endSession().catch(() => {})
    navigate('/connexion', { replace: true })
  }

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">Aller au contenu</a>
      <header className="noria-topbar">
        <div className="noria-topbar-inner">
          <Link className="brand" to="/" aria-label={`baweba, ${navigation.home.toLowerCase()}`}>
            <img className="app-logo" src={`${import.meta.env.BASE_URL}baweba-logo.png`} width="44" height="44" alt="" />
            <span>baweba</span>
          </Link>
          <nav className="noria-nav" aria-label="Navigation principale">
            <Link className="flow-button flow-button-secondary" to={workspace} aria-current={pathname === workspace ? 'page' : undefined}>
              <LayoutDashboard size={16} aria-hidden="true" /> {navigation.workspace}
            </Link>
            {session ? (
              <button className="icon-button" aria-label={navigation.logout} title={navigation.logout} type="button" onClick={logout}><LogOut size={19} aria-hidden="true" /></button>
            ) : (
              <Link className="flow-button" to="/inscription">{navigation.register}</Link>
            )}
          </nav>
        </div>
      </header>
      <main className="noria-main" id="main-content" tabIndex={-1} ref={main}>
        <Routes>
          <Route path="/" element={<Welcome session={session} />} />
          <Route path="/connexion" element={<AuthPage key="login" />} />
          <Route path="/inscription" element={<AuthPage key="register" registration />} />
          <Route path="/candidature" element={session && session.role !== 'user'
            ? <Navigate replace to={workspacePath(session.role)} /> : <ApplicationForm signedIn={Boolean(session)} />} />
          <Route path="/espace-candidat" element={<Protected session={session} roles={['user']}><CandidateDashboard /></Protected>} />
          <Route path="/banque" element={<Protected session={session} roles={['admin', 'bank_agent']}><BankDashboard admin={session?.role === 'admin'} /></Protected>} />
          <Route path="/banque/dossiers/:id" element={<Protected session={session} roles={['admin', 'bank_agent']}><BankApplicationPage /></Protected>} />
          <Route path="/banque/classement" element={<Protected session={session} roles={['admin', 'bank_agent']}><BankRanking /></Protected>} />
          <Route path="/partenaire" element={<Protected session={session} roles={['partner']}><PartnerDashboard /></Protected>} />
          <Route path="/partenaire/dossiers/:id" element={<Protected session={session} roles={['partner']}><PartnerApplicationPage /></Protected>} />
          <Route path="/administration" element={<Protected session={session} roles={['admin']}><Suspense fallback={<p className="flow-page" role="status">Chargement des statistiques…</p>}><AdminDashboard /></Suspense></Protected>} />
          <Route path="/administration/partenaires/nouveau" element={<Protected session={session} roles={['admin']}><PartnerCreateForm /></Protected>} />
          <Route path="*" element={<section className="flow-page"><h1>Page introuvable</h1><Link to="/">Retour à l’accueil</Link></section>} />
        </Routes>
      </main>
      <footer className="noria-footer"><div><span>baweba · Prototype de démonstration</span><a href="mailto:assistance@baweba.example">Aide</a></div></footer>
    </div>
  )
}
