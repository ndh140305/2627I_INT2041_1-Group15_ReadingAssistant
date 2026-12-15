export type ApiError = { status: number; detail: string }

const BASE = ''

let accessToken: string | null = null
let onUnauthorized: (() => void) | null = null

export function setAccessToken(token: string | null) {
  accessToken = token
}

export function getAccessToken() {
  return accessToken
}

export function setUnauthorizedHandler(handler: (() => void) | null) {
  onUnauthorized = handler
}

async function parseError(response: Response): Promise<ApiError> {
  let detail = `Lỗi ${response.status}`
  try {
    const body = await response.json()
    if (body && typeof body.detail === 'string') detail = body.detail
    else if (body && Array.isArray(body.detail)) detail = body.detail.map((d: { msg: string }) => d.msg).join('; ')
  } catch {
    // ignore parse failures
  }
  return { status: response.status, detail }
}

type RequestOptions = {
  method?: string
  body?: unknown
  formData?: FormData
  retry?: boolean
}

async function rawFetch(path: string, options: RequestOptions): Promise<Response> {
  const headers: Record<string, string> = {}
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`
  let body: BodyInit | undefined
  if (options.formData) {
    body = options.formData
  } else if (options.body !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(options.body)
  }
  return fetch(`${BASE}${path}`, {
    method: options.method ?? 'GET',
    headers,
    body,
    credentials: 'include',
  })
}

let refreshPromise: Promise<boolean> | null = null

async function tryRefresh(): Promise<boolean> {
  if (!refreshPromise) {
    refreshPromise = (async () => {
      const response = await fetch(`${BASE}/api/auth/refresh`, {
        method: 'POST',
        credentials: 'include',
      })
      if (!response.ok) return false
      const data = (await response.json()) as { access_token: string }
      accessToken = data.access_token
      return true
    })().finally(() => {
      refreshPromise = null
    })
  }
  return refreshPromise
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  let response = await rawFetch(path, options)
  if (response.status === 401 && options.retry !== false) {
    const refreshed = await tryRefresh()
    if (refreshed) {
      response = await rawFetch(path, options)
    } else if (onUnauthorized) {
      onUnauthorized()
    }
  }
  if (!response.ok) {
    throw await parseError(response)
  }
  if (response.status === 204) return undefined as T
  const text = await response.text()
  return text ? (JSON.parse(text) as T) : (undefined as T)
}

export async function apiForm<T>(path: string, formData: FormData): Promise<T> {
  return apiRequest<T>(path, { method: 'POST', formData })
}

export async function apiBlob(path: string): Promise<Blob> {
  let response = await rawFetch(path, {})
  if (response.status === 401) {
    const refreshed = await tryRefresh()
    if (refreshed) response = await rawFetch(path, {})
  }
  if (!response.ok) throw await parseError(response)
  return response.blob()
}

export { tryRefresh }
