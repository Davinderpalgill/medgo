import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { HOME, useAuth } from './AuthContext'

/** Gate a route tree: must be signed in, and (optionally) hold one of `roles`. */
export default function RequireRole({ roles }) {
  const { user, loading } = useAuth()
  const location = useLocation()

  if (loading) return <div className="splash">Loading…</div>
  if (!user) return <Navigate to="/login" replace state={{ from: location }} />
  if (roles && !roles.includes(user.role)) return <Navigate to={HOME[user.role]} replace />
  return <Outlet />
}
