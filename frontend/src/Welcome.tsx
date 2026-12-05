import { ArrowRight, BriefcaseBusiness, FileCheck2, ShieldCheck, UsersRound } from 'lucide-react'
import { Link } from 'react-router-dom'
import { workspacePath, type Session } from './auth'

export function Welcome({ session }: { session: Session | null }) {
  return (
    <section className="flow-page home-page" aria-labelledby="welcome-title">
      <div className="home-hero">
        <div>
          <p className="home-kicker">Programme d’inclusion financière</p>
          <h1 id="welcome-title">Un dossier pour ouvrir de nouvelles portes.</h1>
          <p>Présentez votre projet ou votre parcours professionnel. Suivez votre dossier auprès de la banque et de ses partenaires depuis un même espace.</p>
          <div className="flex flex-wrap gap-3">
            <Link className="flow-button" to={session ? workspacePath(session.role) : '/inscription'}>
              {session ? 'Accéder à mon espace' : 'Créer mon compte'} <ArrowRight size={18} aria-hidden="true" />
            </Link>
            {!session && <Link className="flow-button flow-button-light" to="/candidature">Déposer une candidature</Link>}
          </div>
        </div>
        <ol className="home-process" aria-label="Le parcours baweba">
          <li><FileCheck2 size={21} aria-hidden="true" /><div><strong>Déposez votre dossier</strong><span>Votre profil, votre CV et votre photo.</span></div></li>
          <li><UsersRound size={21} aria-hidden="true" /><div><strong>Suivez l’étude</strong><span>La banque examine le dossier ou l’oriente vers un partenaire.</span></div></li>
          <li><ShieldCheck size={21} aria-hidden="true" /><div><strong>Recevez la décision</strong><span>En cas d’issue favorable, un compte de démonstration est créé.</span></div></li>
        </ol>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <article className="flow-card home-profile"><BriefcaseBusiness size={22} aria-hidden="true" /><div><h2>Porteur de projet</h2><p>Présentez votre startup et votre besoin de financement pour étude par la banque.</p></div></article>
        <article className="flow-card home-profile"><UsersRound size={22} aria-hidden="true" /><div><h2>En recherche d’emploi</h2><p>Votre dossier peut être transmis à une société partenaire de votre domaine.</p></div></article>
      </div>
    </section>
  )
}
