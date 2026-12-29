export const API_BASE = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '')

export function mediaUrl(value?: string | null) {
  if (!value) return ''
  if (value.startsWith('blob:') || value.startsWith('data:')) return value
  if (value.startsWith('/')) return `${API_BASE}${value}`
  try {
    const parsed = new URL(value)
    if (API_BASE && (['localhost', '127.0.0.1'].includes(parsed.hostname) || parsed.pathname.startsWith('/api/media/file/'))) {
      return `${API_BASE}${parsed.pathname}${parsed.search}`
    }
    if (window.location.protocol === 'https:' && parsed.protocol === 'http:') parsed.protocol = 'https:'
    return parsed.toString()
  } catch {
    return value
  }
}

export class ApiError extends Error {
  status: number
  detail: any
  constructor(message: string, status: number, detail?: any) {
    super(message)
    this.status = status
    this.detail = detail
  }
}

export function getToken() {
  return localStorage.getItem('dor_token')
}

export function setToken(token: string | null) {
  if (token) localStorage.setItem('dor_token', token)
  else localStorage.removeItem('dor_token')
}

export async function api<T = any>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = { ...(options.headers as any) }
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  if (!(options.body instanceof FormData) && options.body && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json'
  }
  let response: Response
  try {
    response = await fetch(`${API_BASE}${path}`, { ...options, headers })
  } catch {
    throw new ApiError('डोर could not reach the server. Check your connection and try again.', 0)
  }
  if (response.status === 204) return undefined as T
  const contentType = response.headers.get('content-type') || ''
  const data = contentType.includes('application/json') ? await response.json().catch(() => ({})) : await response.text()
  if (!response.ok) {
    if (response.status === 401 && getToken() && !path.startsWith('/api/auth/login') && !path.startsWith('/api/auth/register') && !path.startsWith('/api/auth/forgot-password') && !path.startsWith('/api/auth/reset-password')) {
      setToken(null)
      const current = window.location.pathname + window.location.search
      if (!current.startsWith('/login') && !current.startsWith('/register')) {
        window.location.assign(`/login?next=${encodeURIComponent(current)}`)
      }
    }
    const detail = data?.detail
    const message =
      typeof detail === 'string'
        ? detail
        : Array.isArray(detail)
          ? detail.map((item: any) => item.msg || JSON.stringify(item)).join(' ')
          : data?.message || 'Something went wrong. Please try again.'
    throw new ApiError(message, response.status, detail)
  }
  return data as T
}

export const get = <T = any>(path: string) => api<T>(path)
export const post = <T = any>(path: string, body?: any) =>
  api<T>(path, { method: 'POST', body: body instanceof FormData ? body : body === undefined ? undefined : JSON.stringify(body) })
export const put = <T = any>(path: string, body?: any) => api<T>(path, { method: 'PUT', body: JSON.stringify(body) })
export const patch = <T = any>(path: string, body?: any) => api<T>(path, { method: 'PATCH', body: JSON.stringify(body) })
export const del = <T = any>(path: string) => api<T>(path, { method: 'DELETE' })

export async function uploadMedia(file: File | Blob, filename: string, familyId?: string | null, kind?: string) {
  const form = new FormData()
  form.append('file', file, filename)
  if (familyId) form.append('family_id', familyId)
  if (kind) form.append('kind', kind)
  return api<any>('/api/media/upload', { method: 'POST', body: form })
}

export function initials(name?: string | null) {
  const parts = (name || 'D').trim().split(/\s+/).filter(Boolean)
  return (parts[0]?.[0] || 'D').toUpperCase() + (parts[1]?.[0] || '').toUpperCase()
}

export function avatarColor(name?: string | null) {
  const colors = ['#B45F3F', '#8E6C88', '#6F8F72', '#B5854A', '#7C6A9A', '#A35D62', '#4F7C82']
  let sum = 0
  for (const ch of name || 'डोर') sum += ch.charCodeAt(0)
  return colors[sum % colors.length]
}

export function formatDate(value?: string | null) {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  return new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }).format(date)
}

export function formatTime(value?: string | null) {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  return new Intl.DateTimeFormat('en-IN', { hour: 'numeric', minute: '2-digit' }).format(date)
}

export function timeAgo(value?: string | null) {
  if (!value) return ''
  const date = new Date(value)
  const seconds = Math.floor((Date.now() - date.getTime()) / 1000)
  if (Number.isNaN(seconds) || seconds < 0) return formatDate(value)
  if (seconds < 60) return 'just now'
  const minutes = Math.floor(seconds / 60)
  if (minutes < 60) return `${minutes} min ago`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours} hr ago`
  const days = Math.floor(hours / 24)
  if (days < 7) return `${days} day${days > 1 ? 's' : ''} ago`
  return formatDate(value)
}

export const LANGUAGES = [
  ['en-IN', 'English'],
  ['hi-IN', 'Hindi'],
  ['bn-IN', 'Bengali'],
  ['mr-IN', 'Marathi'],
  ['te-IN', 'Telugu'],
  ['ta-IN', 'Tamil'],
  ['gu-IN', 'Gujarati'],
  ['kn-IN', 'Kannada'],
  ['ml-IN', 'Malayalam'],
  ['pa-IN', 'Punjabi'],
  ['od-IN', 'Odia'],
  ['ur-IN', 'Urdu'],
]

export const CATEGORIES = ['everyday', 'family', 'food', 'travel', 'work', 'college', 'celebration', 'birthday', 'festival', 'other']
export const REACTION_EMOJIS = ['❤️', '🤗', '🫂', '🌸', '😊']
