/* eslint-disable react-refresh/only-export-components */
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { getMe, login, logout, refresh, register, type User } from '../api/auth'
import { setAccessToken } from '../api/client'

type AuthContextValue = {
  user: User | null
  loading: boolean
  login: (email: string, password: string) => Promise<User>
  register: (email: string, password: string, displayName?: string) => Promise<User>
  logout: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    refresh()
      .then(async (tokens) => {
        setAccessToken(tokens.access_token)
        setUser(await getMe())
      })
      .catch(() => setAccessToken(null))
      .finally(() => setLoading(false))
  }, [])

  const loginUser = async (email: string, password: string) => {
    const token = await login({ email, password })
    setAccessToken(token.access_token)
    const current = await getMe()
    setUser(current)
    return current
  }

  const registerUser = async (email: string, password: string, displayName?: string) => {
    return register({ email, password, display_name: displayName })
  }

  const logoutUser = async () => {
    await logout()
    setAccessToken(null)
    setUser(null)
  }

  return (
    <AuthContext.Provider value={{ user, loading, login: loginUser, register: registerUser, logout: logoutUser }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside AuthProvider')
  return context
}
