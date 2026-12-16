import { locale, t as i18nText } from '@/i18n'
export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

export function translateApiMessage(message: string): string {
  if (locale.value !== 'en-US') return message
  if (message.includes('\u7528\u6237\u540d\u6216\u5bc6\u7801\u9519\u8bef')) return 'Invalid username or password'
  if (message.includes('\u5f53\u524d\u4e0d\u53ef\u7528\uff0c\u65e0\u6cd5\u8f6c\u6d3e')) return 'This agent is currently unavailable and cannot be reassigned'
  if (message.includes('\u6743\u9650\u4e0d\u8db3')) return 'Permission denied'
  if (message.includes('\u4e0d\u5b58\u5728')) return 'Not found'
  return message
}

type UnauthorizedHandler = () => void
let onUnauthorized: UnauthorizedHandler | null = null

export function setUnauthorizedHandler(fn: UnauthorizedHandler): void {
  onUnauthorized = fn
}

const TOKEN_KEY = 'muse_access_token'

export function getStoredToken(): string {
  const sessionToken = sessionStorage.getItem(TOKEN_KEY)
  if (sessionToken) return sessionToken
  const legacyToken = localStorage.getItem(TOKEN_KEY)
  if (!legacyToken) return ''
  sessionStorage.setItem(TOKEN_KEY, legacyToken)
  localStorage.removeItem(TOKEN_KEY)
  return legacyToken
}

export function setStoredToken(token: string): void {
  if (token) {
    sessionStorage.setItem(TOKEN_KEY, token)
  } else {
    sessionStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(TOKEN_KEY)
  }
}

export async function apiRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  if (!headers.has('Content-Type') && init.body && !(init.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json')
  }
  const token = getStoredToken()
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`)
  }

  const res = await fetch(path, { ...init, headers })
  let payload: Record<string, unknown> = {}
  try {
    payload = (await res.json()) as Record<string, unknown>
  } catch {
    payload = {}
  }

  if (res.status === 401) {
    if (onUnauthorized && !path.startsWith('/api/auth/login')) {
      onUnauthorized()
    }
    throw new ApiError(translateApiMessage(String(payload.detail || i18nText("settings.0063"))), 401)
  }
  if (!res.ok) {
    throw new ApiError(translateApiMessage(String(payload.detail || i18nText("settings.0064", { "0": res.status }))), res.status)
  }
  return payload.data as T
}
