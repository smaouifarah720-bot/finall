export const locale = { language: 'fr', direction: 'ltr', format: 'fr-FR' } as const

export const navigation = {
  home: 'Accueil',
  login: 'Connexion',
  register: 'Créer un compte',
  workspace: 'Mon espace',
  logout: 'Se déconnecter',
}

export const workflowLabels: Record<string, string> = {
  submitted: 'Dossier reçu',
  analyzed: 'CV analysé',
  review: 'En vérification',
  bank_pending: 'En attente de la banque',
  owner_assessment: 'Projet en évaluation',
  owner_credit: 'Décision de crédit en cours',
  credit_approved: 'Crédit accordé',
  credit_declined: 'Crédit refusé',
  partner_assignment: 'Dossier affecté à une société',
  partner_review: 'Étude par la société partenaire',
  partner_accepted: 'Candidature retenue par la société',
  partner_declined: 'Dossier refusé par la société',
  interview_scheduled: 'Entretien planifié',
  interview_complete: 'Entretien terminé',
  accepted: 'Dossier accepté',
  account_opening: 'Ouverture du compte en cours',
  account_created: 'Compte créé',
  rejected: 'Dossier refusé',
}

export function statusLabel(status: string) {
  return workflowLabels[status] ?? status
}

const dateTime = new Intl.DateTimeFormat(locale.format, { dateStyle: 'medium', timeStyle: 'short' })

export function formatDate(value: string) {
  return dateTime.format(new Date(value))
}
