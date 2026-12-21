import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth/AuthContext'
import { useNotifications } from '../notifications/NotificationsContext'
import Icon from './Icon'

const NAV = {
  admin: [
    { to: '/admin', label: 'Analytics', icon: 'dashboard' },
    { to: '/people', label: 'People', icon: 'users' },
    { to: '/locations', label: 'Places', icon: 'pin' },
  ],
  place_admin: [
    { to: '/my-place', label: 'My place', icon: 'pin' },
    { to: '/dashboard', label: 'Dashboard', icon: 'dashboard' },
    { to: '/people', label: 'People', icon: 'users' },
  ],
  manager: [
    { to: '/dashboard', label: 'Dashboard', icon: 'dashboard' },
    { to: '/people', label: 'People', icon: 'users' },
  ],
  helper: [],
}

const ROLE_LABEL = { admin: 'Admin', place_admin: 'Place admin', manager: 'Manager', helper: 'Floor staff' }

export default function Layout() {
  const { user, logout } = useAuth()
  const { unread, toast, dismissToast } = useNotifications()
  const navigate = useNavigate()
  const links = [
    ...NAV[user.role],
    { to: '/tasks', label: 'Tasks', icon: 'tasks' },
    { to: '/notifications', label: 'Alerts', icon: 'bell', badge: unread },
  ]

  return (
    <div className="shell">
      <header className="topbar">
        <span className="brand">MedGO</span>
        <span className="topbar-spacer" />
        <span className="who">
          <strong>{user.display_name}</strong>
          <small>
            {ROLE_LABEL[user.role]}
            {user.place ? ` · ${user.place.name}` : ''}
          </small>
        </span>
        <button
          className="icon-btn" aria-label="Sign out"
          onClick={() => { logout(); navigate('/login') }}
        >
          <Icon name="logout" />
        </button>
      </header>

      <nav className="nav" aria-label="Main">
        {links.map((l) => (
          <NavLink key={l.to} to={l.to} className={({ isActive }) => `nav-link${isActive ? ' active' : ''}`}>
            <span className="nav-icon">
              <Icon name={l.icon} />
              {l.badge > 0 && <span className="badge">{l.badge > 99 ? '99+' : l.badge}</span>}
            </span>
            <span className="nav-label">{l.label}</span>
          </NavLink>
        ))}
      </nav>

      <main className="content">
        <Outlet />
      </main>

      {toast && (
        <button
          className="toast" role="status"
          onClick={() => { dismissToast(); if (toast.task) navigate(`/tasks/${toast.task}`) }}
        >
          {toast.text}
        </button>
      )}
    </div>
  )
}
