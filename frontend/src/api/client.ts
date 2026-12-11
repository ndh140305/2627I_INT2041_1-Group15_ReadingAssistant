let accessToken: string | null = null

export function setAccessToken(token: string | null) {
  accessToken = token
}

export async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers)
  if (accessToken) headers.set('Authorization', `Bearer ${accessToken}`)
  if (options.body && !(options.body instanceof FormData)) headers.set('Content-Type', 'application/json')

  let response = await fetch(path, { ...options, headers, credentials: 'include' })
  if (response.status === 401 && path !== '/api/auth/refresh' && path !== '/api/auth/login') {
    const refresh = await fetch('/api/auth/refresh', { method: 'POST', credentials: 'include' })
    if (!refresh.ok) {
      setAccessToken(null)
      throw new Error('Phiên đăng nhập đã hết hạn')
    }
    const refreshed = await refresh.json() as { access_token: string }
    setAccessToken(refreshed.access_token)
    headers.set('Authorization', `Bearer ${refreshed.access_token}`)
    response = await fetch(path, { ...options, headers, credentials: 'include' })
  }
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: 'Có lỗi xảy ra' })) as { detail?: string }
    throw new Error(body.detail || 'Có lỗi xảy ra')
  }
  return response.status === 204 ? ({} as T) : response.json() as Promise<T>
}
