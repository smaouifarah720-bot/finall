export type ProfileType = 'owner' | 'other'
export type AuthRole = 'admin' | 'bank_agent' | 'partner' | 'user'

export type SubmittedApplication = {
  id: number
  reference: string
  status: string
  resume_domain: string
}

export type UserProfile = {
  id: number
  first_name: string
  last_name: string
  email: string
  role: AuthRole
}

export type StartupProject = {
  id: number
  name: string
  sector: string
  description: string
  requested_amount: string
  score: number
}

export type CVAnalysis = { domain: string; skills: string[]; score: number }
export type InterviewDetails = {
  id: number
  scheduled_at: string | null
  location: string
  partner_name: string | null
  status: string
}

export type CandidateApplication = SubmittedApplication & {
  profile_type: ProfileType
  cv_analysis: CVAnalysis | null
  startup_project: StartupProject | null
  interview: InterviewDetails | null
  account: { account_reference: string; opened_at: string | null } | null
}

export type TimelineEvent = { previous_status: string; new_status: string; created_at: string }

export type CandidateNotification = {
  id: number
  title: string
  message: string
  event_key: string
  read: boolean
  created_at: string
}

export type Page<T> = { count: number; next: string | null; previous: string | null; results: T[] }
export type NotificationPage = Page<CandidateNotification> & { unread_count: number }

export type BankApplicationRow = SubmittedApplication & {
  first_name: string
  last_name: string
  profile_type: ProfileType
  cv_score: number | null
  partner_name: string | null
  created_at: string
}

export type BankApplication = {
  id: number
  reference: string
  first_name: string
  last_name: string
  cin: string
  email: string
  profile_type: ProfileType
  status: string
  resume_domain: string
  cv_name: string
  photo_name: string
  cv_analysis: CVAnalysis | null
  startup_project: StartupProject | null
  classification_confidence: number
  owner_score: number | null
  owner_rank: number | null
  credit_decision: string
  partner_name: string
  partner_decision: string
  interview_at: string | null
  interview_status: string
  interview_location: string
  account_status: string
  account_reference: string
  account_opened_at: string | null
  decision_note: string
  events: { previous_status: string; new_status: string; note: string; created_at: string }[]
}

export type BankPartner = { id: number; name: string; domain: string; domains: string[] }
export type RankedProject = {
  rank: number
  application: number
  project_name: string
  sector: string
  requested_amount: string
  score: number
  decision: string
}

export type PartnerAssignment = {
  id: number
  application: number
  reference: string
  first_name: string
  last_name: string
  profile_type: ProfileType
  domain: string
  application_status: string
  partner_name: string
  decision: 'pending' | 'accepted' | 'declined'
  assigned_at: string | null
  note: string
  cv_available: boolean
  cv_analysis: CVAnalysis | null
  interview: InterviewDetails | null
}

export type StatsOverview = {
  total: number
  owners: number
  employment: number
  accounts_opened: number
  by_status: { status: string; count: number }[]
  by_domain: { resume_domain: string; count: number }[]
  daily_submissions: { date: string; count: number }[]
}
