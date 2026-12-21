import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { api } from '../api/client'
import { useAuth } from '../auth/AuthContext'
import { useSocket } from '../hooks/useSocket'

const Ctx = createContext(null)
export const useNotifications = () => useContext(Ctx)

export function NotificationsProvider({ children }) {
  const { user } = useAuth()
  const [items, setItems] = useState([])
  const [toast, setToast] = useState(null)
  // Bumped on any push or local action so task lists know to refetch.
  const [version, setVersion] = useState(0)
  const bump = useCallback(() => setVersion((v) => v + 1), [])

  const load = useCallback(() => {
    api('/api/notifications/', { params: { page_size: 50 } })
      .then((d) => setItems(d.results))
      .catch(() => {})
  }, [])

  useEffect(() => {
    if (user) load()
    else setItems([])
  }, [user, load])

  useSocket(
    '/ws/notifications/',
    (event, data) => {
      if (event !== 'notification.created') return
      setItems((prev) => (prev.some((n) => n.id === data.id) ? prev : [data, ...prev]))
      setToast(data)
      bump()
    },
    { enabled: Boolean(user), onOpen: (reconnected) => reconnected && (load(), bump()) },
  )

  useEffect(() => {
    if (!toast) return undefined
    const t = setTimeout(() => setToast(null), 5000)
    return () => clearTimeout(t)
  }, [toast])

  const markRead = useCallback(async (id) => {
    setItems((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)))
    await api(`/api/notifications/${id}/read/`, { method: 'POST' }).catch(() => {})
  }, [])

  const markAllRead = useCallback(async () => {
    setItems((prev) => prev.map((n) => ({ ...n, is_read: true })))
    await api('/api/notifications/read-all/', { method: 'POST' }).catch(() => {})
  }, [])

  const value = useMemo(
    () => ({
      items, unread: items.filter((n) => !n.is_read).length, toast, dismissToast: () => setToast(null),
      markRead, markAllRead, version, bump,
    }),
    [items, toast, markRead, markAllRead, version, bump],
  )
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}
