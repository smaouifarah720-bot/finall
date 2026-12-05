import { useEffect, useRef, useState, type FormEvent } from 'react'
import { ArrowLeft, ArrowRight, BriefcaseBusiness, Check, FileCheck2, ShieldAlert, Upload, UsersRound } from 'lucide-react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { errorMessage, httpStatus } from './api'
import { requestApi, saveSession, type Session } from './auth'
import type { CandidateApplication, ProfileType, SubmittedApplication, UserProfile } from './dashboards/types'

const steps = ['Identité', 'Profil', 'Documents']
const emptyIdentity = { first_name: '', last_name: '', cin: '', email: '', password: '' }
const uploads = {
  cv: { title: 'CV', accept: '.pdf,.docx,.txt', size: 10, detail: 'PDF, DOCX ou TXT' },
  photo: { title: 'Photo', accept: '.jpg,.jpeg,.png,.webp', size: 5, detail: 'JPG, PNG ou WEBP' },
}

export function ApplicationForm({ signedIn }: { signedIn: boolean }) {
  const navigate = useNavigate()
  const heading = useRef<HTMLHeadingElement>(null)
  const [step, setStep] = useState(0)
  const [identity, setIdentity] = useState(emptyIdentity)
  const [profile, setProfile] = useState<ProfileType | ''>('')
  const [files, setFiles] = useState<Record<keyof typeof uploads, File | null>>({ cv: null, photo: null })
  const [consent, setConsent] = useState(false)
  const [busy, setBusy] = useState(false)
  const [existing, setExisting] = useState(false)
  const [checking, setChecking] = useState(signedIn)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!signedIn) return
    const controller = new AbortController()
    const options = { signal: controller.signal }
    Promise.all([
      requestApi<CandidateApplication>('/applications/mine/', options).catch(reason => {
        if (httpStatus(reason) === 404) return null
        throw reason
      }),
      requestApi<UserProfile>('/auth/me/', options),
    ]).then(([application, user]) => {
      if (controller.signal.aborted) return
      setExisting(Boolean(application))
      setIdentity(current => ({ ...current, first_name: user.first_name, last_name: user.last_name }))
    }).catch(reason => {
      if (!controller.signal.aborted) setError(errorMessage(reason, 'Impossible de vérifier votre dossier.'))
    }).finally(() => {
      if (!controller.signal.aborted) setChecking(false)
    })
    return () => controller.abort()
  }, [signedIn])

  useEffect(() => {
    heading.current?.focus()
  }, [step, checking])

  function changeStep(next: number) {
    setError('')
    setStep(next)
  }

  function receiveFile(field: keyof typeof uploads, file?: File) {
    if (!file) return
    const rules = uploads[field]
    const extension = file.name.slice(file.name.lastIndexOf('.')).toLowerCase()
    if (!rules.accept.split(',').includes(extension) || file.size === 0 || file.size > rules.size * 1024 ** 2) {
      setError(`${rules.title} invalide. Formats acceptés ${rules.detail}, ${rules.size} Mo maximum.`)
      return
    }
    setFiles(current => ({ ...current, [field]: file }))
    setError('')
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    if (step === 1 && !profile) {
      setError('Choisissez votre profil.')
      return
    }
    if (step < 2) {
      changeStep(step + 1)
      return
    }
    if (!files.cv || !files.photo || !consent) {
      setError('Ajoutez un CV et une photo, puis confirmez votre consentement.')
      return
    }
    const body = new FormData()
    for (const [name, value] of Object.entries(identity)) {
      if (!signedIn || (name !== 'email' && name !== 'password')) body.set(name, value)
    }
    body.set('profile_type', profile)
    body.set('consent', 'true')
    body.set('cv', files.cv)
    body.set('photo', files.photo)
    setBusy(true)
    try {
      const data = await requestApi<SubmittedApplication & Partial<Session>>('/applications/', { method: 'POST', data: body })
      if (data.access && data.refresh && data.role) saveSession({ access: data.access, refresh: data.refresh, role: data.role })
      navigate('/espace-candidat', { replace: true })
    } catch (reason) {
      setError(errorMessage(reason, 'Votre candidature n’a pas pu être envoyée.'))
    } finally {
      setBusy(false)
    }
  }

  if (existing) return <Navigate replace to="/espace-candidat" />
  if (checking && signedIn) return <div className="flow-page"><p role="status">Vérification de votre dossier…</p></div>

  function identityField(key: keyof typeof identity, label: string, options: React.InputHTMLAttributes<HTMLInputElement> = {}) {
    return <label className="flow-field">{label}<input {...options} name={key} value={identity[key]} onChange={event => {
      const value = event.target.value
      setIdentity(current => ({ ...current, [key]: value }))
    }} required /></label>
  }

  return (
    <section className="flow-page application-page" aria-labelledby="application-title">
      <div className="application-aside">
        <h1 id="application-title">Votre candidature</h1>
        <p>Préparez vos pièces et choisissez le parcours qui correspond à votre situation.</p>
        <ol className="wizard-steps" aria-label="Progression de la candidature">
          {steps.map((title, index) => <li key={title} aria-current={step === index ? 'step' : undefined} data-complete={index < step}>
            <span>{index < step ? <Check size={15} aria-label="Terminée" /> : index + 1}</span>{title}
          </li>)}
        </ol>
        <p className="demo-note"><ShieldAlert size={18} aria-hidden="true" /> Utilisez uniquement des documents et identités fictifs.</p>
      </div>
      <form className="flow-card flow-form wizard-card" onSubmit={submit}>
        <div><p className="flow-kicker">Étape {step + 1} sur {steps.length}</p><h2 tabIndex={-1} ref={heading}>{steps[step]}</h2></div>
        {step === 0 && <>
          <div className="grid gap-4 sm:grid-cols-2">
            {identityField('first_name', 'Prénom', { autoComplete: 'given-name', maxLength: 100 })}
            {identityField('last_name', 'Nom', { autoComplete: 'family-name', maxLength: 100 })}
          </div>
          {identityField('cin', 'Numéro de CIN', { autoComplete: 'off', maxLength: 32 })}
          {!signedIn && <>
            {identityField('email', 'Adresse e-mail', { type: 'email', autoComplete: 'email', maxLength: 150 })}
            {identityField('password', 'Mot de passe (12 caractères minimum)', { type: 'password', autoComplete: 'new-password', minLength: 12 })}
            <p className="flow-muted">Un compte sera créé au dépôt. <Link to="/connexion">J’ai déjà un compte</Link></p>
          </>}
        </>}
        {step === 1 && <fieldset className="wizard-profiles">
          <legend>Quel parcours souhaitez-vous suivre ?</legend>
          <label className="wizard-option"><input type="radio" name="profile" value="owner" checked={profile === 'owner'} onChange={() => setProfile('owner')} required />
            <BriefcaseBusiness size={22} aria-hidden="true" /><span><strong>Porteur de projet</strong><small>Je présente un projet de startup à la banque.</small></span>
          </label>
          <label className="wizard-option"><input type="radio" name="profile" value="other" checked={profile === 'other'} onChange={() => setProfile('other')} required />
            <UsersRound size={22} aria-hidden="true" /><span><strong>En recherche d’emploi</strong><small>Je souhaite rejoindre une entreprise partenaire.</small></span>
          </label>
        </fieldset>}
        {step === 2 && <>
          {(Object.keys(uploads) as (keyof typeof uploads)[]).map(field => <label key={field} className="wizard-upload" onDragOver={event => event.preventDefault()} onDrop={event => {
            event.preventDefault()
            if (!busy) receiveFile(field, event.dataTransfer.files[0])
          }}>
            {files[field] ? <FileCheck2 size={23} aria-hidden="true" /> : <Upload size={23} aria-hidden="true" />}
            <span><strong>{files[field]?.name ?? `Choisir ${field === 'cv' ? 'un CV' : 'une photo'}`}</strong><small>{uploads[field].detail} · {uploads[field].size} Mo maximum</small></span>
            <input aria-label={`Choisir ${field === 'cv' ? 'un CV' : 'une photo'}`} type="file" accept={uploads[field].accept} disabled={busy} onChange={event => receiveFile(field, event.target.files?.[0])} />
          </label>)}
          <label className="wizard-consent"><input type="checkbox" checked={consent} onChange={event => setConsent(event.target.checked)} required /> J’accepte que mes informations soient utilisées pour l’étude de ma candidature.</label>
        </>}
        {error && <p className="flow-error" role="alert">{error}</p>}
        <div className="wizard-actions">
          {step > 0 && <button className="flow-button flow-button-secondary" type="button" disabled={busy} onClick={() => changeStep(step - 1)}><ArrowLeft size={16} aria-hidden="true" /> Retour</button>}
          <button className="flow-button" type="submit" disabled={busy}>{busy ? 'Envoi en cours…' : step === 2 ? 'Envoyer le dossier' : 'Continuer'}<ArrowRight size={17} aria-hidden="true" /></button>
        </div>
      </form>
    </section>
  )
}
