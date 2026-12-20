import { createContext, useContext, useEffect, useState } from 'react'
import { api } from './api'

export interface UserInfo {
  id: number
  username: string
  status: string
  permissions: string[]
  roles: { id: number; code: string; name: string }[]
}

interface AuthCtx {
  user: UserInfo | null
  loading: boolean
  refresh: () => Promise<void>
  login: (username: string, password: string) => Promise<void>
  logout: () => Promise<void>
}

const Ctx = createContext<AuthCtx | null>(null)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserInfo | null>(null)
  const [loading, setLoading] = useState(true)

  const refresh = async () => {
    try {
      const r = await api<UserInfo>('/api/auth/me')
      setUser(r.data)
    } catch {
      setUser(null)
    } finally {
      setLoading(false)
    }
  }

  const login = async (username: string, password: string) => {
    await api('/api/auth/login', { method: 'POST', body: JSON.stringify({ username, password }) })
    await refresh()
  }

  const logout = async () => {
    try {
      await api('/api/auth/logout', { method: 'POST' })
    } catch {
      /* 即使退出失败也清空本地登录态 */
    }
    setUser(null)
  }

  useEffect(() => {
    refresh()
  }, [])

  return <Ctx.Provider value={{ user, loading, refresh, login, logout }}>{children}</Ctx.Provider>
}

export function useAuth(): AuthCtx {
  const ctx = useContext(Ctx)
  if (!ctx) throw new Error('useAuth 必须在 AuthProvider 内使用')
  return ctx
}

export function hasPerm(user: UserInfo | null, ...codes: string[]): boolean {
  if (!user) return false
  return codes.some((c) => user.permissions.includes(c))
}

export function canManageAnyContest(user: UserInfo | null): boolean {
  if (!user) return false
  return user.permissions.some((p) => p === 'contest:manage' || p.startsWith('competition:manage:'))
}
