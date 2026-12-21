import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { api, hasTokens, onSessionExpired, setTokens } from '../api/client'

const AuthContext = createContext(null)
export const useAuth = () => useContext(AuthContext)

/** Where each role lands after login. */
export const HOME = { admin: '/admin', place_admin: '/my-place', manager: '/tasks', helper: '/tasks' }

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(hasTokens())

  useEffect(() => {
    if (!hasTokens()) return
    api('/api/auth/me/')
      .then(setUser)
      .catch(() => setTokens(null))
      .finally(() => setLoading(false))
  }, [])

  useEffect(() => onSessionExpired(() => setUser(null)), [])

  const startSession = useCallback((data) => {
    setTokens({ access: data.access, refresh: data.refresh })
    setUser(data.user)
    return data.user
  }, [])

  const login = useCallback(async (email, password) => (
    startSession(await api('/api/auth/login/', { method: 'POST', body: { email, password }, auth: false }))
  ), [startSession])

  /** First sign-in: choose a password with the setup code, then be signed in. */
  const setup = useCallback(async (email, code, password) => (
    startSession(await api('/api/auth/set-password/', { method: 'POST', body: { email, code, password }, auth: false }))
  ), [startSession])

  const logout = useCallback(() => {
    setTokens(null)
    setUser(null)
  }, [])

  const value = useMemo(() => ({ user, loading, login, setup, logout }), [user, loading, login, setup, logout])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
