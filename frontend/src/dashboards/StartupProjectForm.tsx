import { useState, type FormEvent } from 'react'
import { ArrowRight } from 'lucide-react'
import { errorMessage } from '../api'
import { requestApi } from '../auth'

export function StartupProjectForm({ application, onSaved }: { application: number; onSaved: () => void }) {
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSaving(true)
    setError('')
    const fields = new FormData(event.currentTarget)
    try {
      await requestApi('/startup-project/', {
        method: 'POST',
        data: {
          application,
          name: fields.get('name'),
          sector: fields.get('sector'),
          description: fields.get('description'),
          requested_amount: String(fields.get('requested_amount')).trim().replace(',', '.'),
        },
      })
      onSaved()
    } catch (reason) {
      setError(errorMessage(reason, 'Le projet n’a pas pu être transmis.'))
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="flow-form compact-form" onSubmit={submit}>
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="flow-field">Nom du projet<input name="name" maxLength={160} required /></label>
        <label className="flow-field">Secteur<input name="sector" maxLength={80} required /></label>
      </div>
      <label className="flow-field">Description<textarea name="description" rows={4} maxLength={4000} required /></label>
      <label className="flow-field">Montant demandé<input name="requested_amount" inputMode="decimal" pattern="[0-9]{1,12}([.,][0-9]{1,2})?" maxLength={15} required /></label>
      {error && <p className="flow-error" role="alert">{error}</p>}
      <button className="flow-button" type="submit" disabled={saving}>{saving ? 'Envoi en cours…' : 'Transmettre mon projet'}<ArrowRight size={17} aria-hidden="true" /></button>
    </form>
  )
}
