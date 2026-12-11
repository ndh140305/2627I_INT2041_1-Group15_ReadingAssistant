import { apiFetch } from './client'

export type User = {
  id: string
  email: string
  display_name: string | null
  role: string
  is_active: boolean
  threshold: number
  reading_speed_wpm: number | null
  created_at: string
}

export type TokenOut = { access_token: string }

export function register(input: { email: string; password: string; display_name?: string }) {
  return apiFetch<User>('/api/auth/register', { method: 'POST', body: JSON.stringify(input) })
}

export function login(input: { email: string; password: string }) {
  return apiFetch<TokenOut>('/api/auth/login', { method: 'POST', body: JSON.stringify(input) })
}

export function refresh() {
  return apiFetch<TokenOut>('/api/auth/refresh', { method: 'POST' })
}

export function logout() {
  return apiFetch<{ ok: boolean }>('/api/auth/logout', { method: 'POST' })
}

export function getMe() {
  return apiFetch<User>('/api/auth/me')
}
