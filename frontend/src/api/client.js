// Thin fetch wrapper: JWT auth, one transparent refresh on 401, JSON or multipart bodies.
const BASE = import.meta.env.VITE_API_BASE || ''
const KEY = 'medgo.tokens'

let tokens = read()
const listeners = new Set()

function read() {
  try {
    return JSON.parse(localStorage.getItem(KEY))
  } catch {
    return null
  }
}

export function setTokens(next) {
  tokens = next
  try {
    next ? localStorage.setItem(KEY, JSON.stringify(next)) : localStorage.removeItem(KEY)
  } catch {
    /* storage unavailable: session lasts until reload */
  }
}

export const hasTokens = () => Boolean(tokens?.access)
export const onSessionExpired = (fn) => (listeners.add(fn), () => listeners.delete(fn))

export class ApiError extends Error {
  constructor(status, data) {
    super(extractMessage(data) || `Request failed (${status})`)
    this.status = status
    this.data = data
  }
}

function extractMessage(data) {
  if (!data) return ''
  if (typeof data === 'string') return data
  if (data.detail) return data.detail
  const first = Object.entries(data)[0]
  if (!first) return ''
  const [field, value] = first
  const text = Array.isArray(value) ? value[0] : value
  return field === 'non_field_errors' ? text : `${field}: ${text}`
}

let refreshing = null
async function refresh() {
  if (!tokens?.refresh) throw new ApiError(401, { detail: 'Session expired' })
  refreshing ??= fetch(`${BASE}/api/auth/refresh/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh: tokens.refresh }),
  })
    .then(async (res) => {
      if (!res.ok) throw new ApiError(401, { detail: 'Session expired' })
      const data = await res.json()
      setTokens({ ...tokens, access: data.access, refresh: data.refresh || tokens.refresh })
    })
    .finally(() => (refreshing = null))
  return refreshing
}

function expiresSoon(jwt, seconds = 30) {
  try {
    const { exp } = JSON.parse(atob(jwt.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')))
    return exp * 1000 - Date.now() < seconds * 1000
  } catch {
    return true
  }
}

/** Access token that is valid for at least a few more seconds (used for WebSocket URLs). */
export async function freshAccessToken() {
  if (!tokens?.access) return null
  if (expiresSoon(tokens.access)) await refresh().catch(() => expireSession())
  return tokens?.access ?? null
}

function expireSession() {
  setTokens(null)
  listeners.forEach((fn) => fn())
}

export async function api(path, { method = 'GET', body, form, params, auth = true } = {}) {
  const url = new URL(`${BASE}${path}`, window.location.origin)
  Object.entries(params || {}).forEach(([k, v]) => v !== '' && v != null && url.searchParams.set(k, v))

  const send = () => {
    const headers = {}
    if (auth && tokens?.access) headers.Authorization = `Bearer ${tokens.access}`
    let payload
    if (form) payload = form // browser sets the multipart boundary
    else if (body !== undefined) {
      headers['Content-Type'] = 'application/json'
      payload = JSON.stringify(body)
    }
    return fetch(url, { method, headers, body: payload })
  }

  let res = await send()
  if (res.status === 401 && auth && tokens?.refresh) {
    try {
      await refresh()
      res = await send()
    } catch {
      expireSession()
    }
  }
  const data = res.status === 204 ? null : await res.json().catch(() => null)
  if (!res.ok) throw new ApiError(res.status, data)
  return data
}

/** Media links from the API are relative signed links (/api/media/<token>/). */
export const mediaUrl = (path) => (!path ? '' : /^https?:/.test(path) ? path : `${BASE}${path}`)

export function wsUrl(path, token) {
  const origin = BASE ? new URL(BASE) : window.location
  const proto = origin.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${proto}//${origin.host}${path}?token=${encodeURIComponent(token)}`
}
