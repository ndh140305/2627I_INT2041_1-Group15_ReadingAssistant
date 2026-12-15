import { useCallback, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'

import * as authApi from '../api/auth'
import type { User } from '../api/auth'
import { setAccessToken, setUnauthorizedHandler, tryRefresh } from '../api/client'
import { AuthContext } from './context'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)

  const clear = useCallback(() => {
    setAccessToken(null)
    setUser(null)
  }, [])

  useEffect(() => {
    setUnauthorizedHandler(clear)
  }, [clear])

  useEffect(() => {
    let active = true
    ;(async () => {
      const refreshed = await tryRefresh()
      if (refreshed && active) {
        try {
          const current = await authApi.me()
          if (active) setUser(current)
        } catch {
          if (active) clear()
        }
      }
      if (active) setLoading(false)
    })()
    return () => {
      active = false
    }
  }, [clear])

  const login = useCallback(async (email: string, password: string) => {
    const result = await authApi.login(email, password)
    setAccessToken(result.access_token)
    setUser(result.user)
  }, [])

  const register = useCallback(async (email: string, password: string, displayName?: string) => {
    const result = await authApi.register(email, password, displayName)
    setAccessToken(result.access_token)
    setUser(result.user)
  }, [])

  const logout = useCallback(async () => {
    try {
      await authApi.logout()
    } finally {
      clear()
    }
  }, [clear])

  const refreshUser = useCallback(async () => {
    const current = await authApi.me()
    setUser(current)
  }, [])

  const value = useMemo(
    () => ({ user, loading, login, register, logout, setUser, refreshUser }),
    [user, loading, login, register, logout, refreshUser],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
