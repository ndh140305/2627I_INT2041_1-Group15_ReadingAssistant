import { apiRequest } from './client'

export type User = {
  id: string
  email: string
  display_name: string | null
  role: string
  threshold: number
  reading_speed_wpm: number
  created_at: string
}

export type TokenResponse = {
  access_token: string
  token_type: string
  expires_in: number
  user: User
}

export function register(email: string, password: string, displayName?: string) {
  return apiRequest<TokenResponse>('/api/auth/register', {
    method: 'POST',
    body: { email, password, display_name: displayName || null },
  })
}

export function login(email: string, password: string) {
  return apiRequest<TokenResponse>('/api/auth/login', {
    method: 'POST',
    body: { email, password },
  })
}

export function logout() {
  return apiRequest<void>('/api/auth/logout', { method: 'POST', retry: false })
}

export function me() {
  return apiRequest<User>('/api/auth/me')
}

export type Profile = User

export function getProfile() {
  return apiRequest<Profile>('/api/me/profile')
}

export function updateProfile(payload: Partial<Pick<User, 'display_name' | 'threshold' | 'reading_speed_wpm'>>) {
  return apiRequest<Profile>('/api/me/profile', { method: 'PATCH', body: payload })
}
