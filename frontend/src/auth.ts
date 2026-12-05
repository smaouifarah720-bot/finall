import { api, httpStatus, type RequestOptions } from './api'
import type { AuthRole } from './dashboards/types'

export type Session = { access: string; refresh: string; role: AuthRole }

const SESSION_KEY = 'noriaSession'
const SESSION_CHANGE = 'noria-session-change'
let refreshRequest: Promise<Session | null> | undefined
let sessionVersion = 0

export function readSession(): Session | null {
  const stored = sessionStorage.getItem(SESSION_KEY)
  if (!stored) return null
  try {
    const parsed = JSON.parse(stored) as Session | null
    if (
      typeof parsed?.access === 'string' && typeof parsed.refresh === 'string' &&
      ['user', 'admin', 'bank_agent', 'partner'].includes(parsed.role)
    ) return parsed
  } catch {
    // A malformed browser entry is treated as a signed-out session.
  }
  sessionStorage.removeItem(SESSION_KEY)
  return null
}

export function watchSession(listener: () => void) {
  window.addEventListener(SESSION_CHANGE, listener)
  return () => window.removeEventListener(SESSION_CHANGE, listener)
}

export function saveSession(session: Session | null) {
  sessionVersion += 1
  refreshRequest = undefined
  if (session) sessionStorage.setItem(SESSION_KEY, JSON.stringify(session))
  else sessionStorage.removeItem(SESSION_KEY)
  window.dispatchEvent(new Event(SESSION_CHANGE))
}

export async function endSession() {
  const session = readSession()
  saveSession(null)
  if (session) await api.post('/auth/logout/', { refresh: session.refresh })
}

export function workspacePath(role: AuthRole) {
  if (role === 'user') return '/espace-candidat'
  if (role === 'partner') return '/partenaire'
  if (role === 'admin') return '/administration'
  return '/banque'
}

async function refreshSession(session: Session, version: number): Promise<Session | null> {
  try {
    const { data } = await api.post<Pick<Session, 'access' | 'refresh'>>(
      '/auth/refresh/', { refresh: session.refresh },
    )
    if (version !== sessionVersion) return null
    const updated = { ...session, ...data }
    sessionStorage.setItem(SESSION_KEY, JSON.stringify(updated))
    return updated
  } catch (error) {
    if (version === sessionVersion && [400, 401].includes(httpStatus(error) ?? 0)) saveSession(null)
    throw error
  }
}

export async function requestApiResponse<T>(url: string, options: RequestOptions = {}) {
  const session = readSession()
  const version = sessionVersion
  async function send(access?: string) {
    return api.request<T>({
      ...options,
      url,
      headers: { ...options.headers, ...(access && { Authorization: `Bearer ${access}` }) },
    })
  }
  async function retry(access: string) {
    try {
      return await send(access)
    } catch (error) {
      if (httpStatus(error) === 401 && version === sessionVersion) saveSession(null)
      throw error
    }
  }

  try {
    return await send(session?.access)
  } catch (error) {
    if (httpStatus(error) !== 401 || !session || version !== sessionVersion || options.signal?.aborted) {
      throw error
    }
    const current = readSession()
    if (!current) throw error
    if (current.access !== session.access) return retry(current.access)
    const pending = refreshRequest ??= refreshSession(current, version)
    try {
      const updated = await pending
      if (!updated || version !== sessionVersion) throw error
      return await retry(updated.access)
    } finally {
      if (refreshRequest === pending) refreshRequest = undefined
    }
  }
}

export async function requestApi<T>(url: string, options: RequestOptions = {}): Promise<T> {
  return (await requestApiResponse<T>(url, options)).data
}
