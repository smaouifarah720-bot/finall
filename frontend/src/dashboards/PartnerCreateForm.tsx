import { useState, type FormEvent } from 'react'
import { errorMessage } from '../api'
import { requestApi } from '../auth'
import { StaffHeader } from './StaffUI'
import type { BankPartner } from './types'

export function PartnerCreateForm() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [created, setCreated] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const fields = new FormData(form)
    setBusy(true)
    setError('')
    setCreated('')
    try {
      const partner = await requestApi<BankPartner>('/admin/partners/', {
        method: 'POST',
        data: {
          name: fields.get('name'),
          email: fields.get('email'),
          password: fields.get('password'),
          domains: String(fields.get('domains')).split(',').map(domain => domain.trim()).filter(Boolean),
        },
      })
      form.reset()
      setCreated(`${partner.name} est désormais disponible pour les affectations.`)
    } catch (reason) {
      setError(errorMessage(reason, 'Impossible d’ajouter le partenaire.'))
    } finally {
      setBusy(false)
    }
  }

  return <section className="flow-page staff-page">
    <StaffHeader title="Ajouter un partenaire" back={{ to: '/administration', label: 'Retour à l’administration' }} />
    <form id="partner-create-form" className="flow-card flow-form" onSubmit={submit}>
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="flow-field">Nom de la société<input name="name" maxLength={160} required /></label>
        <label className="flow-field">Domaines<input name="domains" placeholder="Finance, Commerce" required /><small>Séparez les domaines par des virgules.</small></label>
        <label className="flow-field">E-mail du contact<input name="email" type="email" maxLength={150} required /></label>
        <label className="flow-field">Mot de passe initial<input name="password" type="password" minLength={8} autoComplete="new-password" required /><small>8 caractères minimum.</small></label>
      </div>
      {error && <p className="flow-error" role="alert">{error}</p>}
      {created && <p className="staff-success" role="status">{created}</p>}
      <button className="flow-button" type="submit" disabled={busy}>{busy ? 'Création…' : 'Créer le partenaire'}</button>
    </form>
  </section>
}
