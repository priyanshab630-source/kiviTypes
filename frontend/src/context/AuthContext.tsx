import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, get, getToken, post, setToken } from '../lib/api'

type AuthContextValue = {
  user: any | null
  families: any[]
  familyId: string | null
  family: any | null
  loading: boolean
  login: (email: string, password: string) => Promise<void>
  register: (email: string, password: string, displayName: string, preferredLanguage?: string) => Promise<void>
  logout: () => Promise<void>
  refreshUser: () => Promise<any>
  refreshFamilies: () => Promise<any[]>
  selectFamily: (id: string) => void
  setUser: (user: any) => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<any | null>(null)
  const [families, setFamilies] = useState<any[]>([])
  const [familyId, setFamilyId] = useState<string | null>(localStorage.getItem('dor_family'))
  const [loading, setLoading] = useState(true)

  const refreshFamilies = useCallback(async () => {
    const result = await get<{ items: any[] }>('/api/families')
    setFamilies(result.items)
    setFamilyId((current) => {
      const next = result.items.find((f) => f.id === current)?.id || result.items[0]?.id || null
      if (next) localStorage.setItem('dor_family', next)
      else localStorage.removeItem('dor_family')
      return next
    })
    return result.items
  }, [])

  const refreshUser = useCallback(async () => {
    const me = await get('/api/auth/me')
    setUser(me)
    return me
  }, [])

  useEffect(() => {
    ;(async () => {
      if (!getToken()) {
        setLoading(false)
        return
      }
      try {
        await refreshUser()
        await refreshFamilies()
      } catch {
        setToken(null)
        setUser(null)
      } finally {
        setLoading(false)
      }
    })()
  }, [refreshFamilies, refreshUser])

  const login = useCallback(
    async (email: string, password: string) => {
      const result = await post('/api/auth/login', { email, password })
      setToken(result.access_token)
      setUser(result.user)
      await refreshFamilies()
    },
    [refreshFamilies],
  )

  const register = useCallback(
    async (email: string, password: string, displayName: string, preferredLanguage?: string) => {
      const result = await post('/api/auth/register', { email, password, display_name: displayName, preferred_language: preferredLanguage || localStorage.getItem('dor_language') || 'en-IN' })
      setToken(result.access_token)
      if (preferredLanguage) localStorage.setItem('dor_language', preferredLanguage)
      setUser(result.user)
      setFamilies([])
      setFamilyId(null)
    },
    [],
  )

  const logout = useCallback(async () => {
    try {
      await post('/api/auth/logout')
    } catch {
      // The local session is cleared even if the server session already expired.
    }
    setToken(null)
    setUser(null)
    setFamilies([])
    setFamilyId(null)
    localStorage.removeItem('dor_family')
  }, [])

  const selectFamily = useCallback((id: string) => {
    setFamilyId(id)
    localStorage.setItem('dor_family', id)
  }, [])

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      families,
      familyId,
      family: families.find((f) => f.id === familyId) || null,
      loading,
      login,
      register,
      logout,
      refreshUser,
      refreshFamilies,
      selectFamily,
      setUser,
    }),
    [user, families, familyId, loading, login, register, logout, refreshUser, refreshFamilies, selectFamily],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside AuthProvider')
  return context
}

export async function updateMe(payload: any) {
  return api('/api/users/me', { method: 'PUT', body: JSON.stringify(payload) })
}
