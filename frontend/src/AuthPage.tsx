import { useState, type FormEvent } from 'react'
import { ArrowRight, LockKeyhole } from 'lucide-react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { api, errorMessage } from './api'
import { readSession, saveSession, workspacePath, type Session } from './auth'

export function AuthPage({ registration = false }: { registration?: boolean }) {
  const navigate = useNavigate()
  const [initialSession] = useState(readSession)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    setBusy(true)
    const values = Object.fromEntries(new FormData(event.currentTarget))
    try {
      const { data } = await api.post<Session>(registration ? '/auth/register/' : '/auth/login/', values)
      saveSession(data)
      navigate(registration ? '/candidature' : workspacePath(data.role), { replace: true })
    } catch (reason) {
      setError(errorMessage(reason, 'La connexion au serveur a échoué. Réessayez.'))
    } finally {
      setBusy(false)
    }
  }

  if (initialSession) return <Navigate replace to={workspacePath(initialSession.role)} />

  return (
    <section className="flow-page auth-page" aria-labelledby="auth-title">
      <div className="flow-card">
        <span className="flow-icon"><LockKeyhole size={21} aria-hidden="true" /></span>
        <h1 id="auth-title">{registration ? 'Créer votre compte' : 'Accéder à votre espace'}</h1>
        <p className="flow-muted">{registration ? 'Créez votre compte pour déposer et suivre votre dossier.' : 'Retrouvez votre dossier et vos dernières mises à jour.'}</p>
        <form className="flow-form" onSubmit={submit}>
          {registration && <div className="grid gap-4 sm:grid-cols-2">
            <label className="flow-field">Prénom<input name="first_name" autoComplete="given-name" maxLength={100} required /></label>
            <label className="flow-field">Nom<input name="last_name" autoComplete="family-name" maxLength={100} required /></label>
          </div>}
          <label className="flow-field">Adresse e-mail<input name="email" type="email" autoComplete={registration ? 'email' : 'username'} maxLength={150} required /></label>
          <label className="flow-field">Mot de passe<input name="password" type="password" autoComplete={registration ? 'new-password' : 'current-password'} minLength={registration ? 12 : undefined} required />
            {registration && <small>12 caractères minimum.</small>}
          </label>
          {error && <p className="flow-error" role="alert">{error}</p>}
          <button className="flow-button" type="submit" disabled={busy}>
            {busy ? 'Veuillez patienter…' : registration ? 'Créer mon compte' : 'Se connecter'}<ArrowRight size={17} aria-hidden="true" />
          </button>
        </form>
        <div className="auth-switch">
          {registration ? 'Vous avez déjà un compte ?' : 'Première visite ?'}{' '}
          <Link to={registration ? '/connexion' : '/inscription'}>{registration ? 'Se connecter' : 'Créer un compte'}</Link>
        </div>
      </div>
    </section>
  )
}
