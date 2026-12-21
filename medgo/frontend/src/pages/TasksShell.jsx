import { useCallback, useEffect, useState } from 'react'
import { NavLink, Outlet, useMatch } from 'react-router-dom'
import { api } from '../api/client'
import Icon from '../components/Icon'
import NewTaskModal from '../components/NewTaskModal'
import StatusBadge, { AssignerTag, PriorityTag } from '../components/StatusBadge'
import { useAuth } from '../auth/AuthContext'
import { useNotifications } from '../notifications/NotificationsContext'
import { fetchAll, fmtDateTime } from '../utils'

const FILTERS = [
  ['', 'All'], ['assigned', 'Assigned'], ['accepted', 'Accepted'],
  ['in_progress', 'In progress'], ['rejected', 'Rejected'], ['completed', 'Completed'],
]

/**
 * Master/detail: task list on the left, chat on the right on wide screens.
 * On phones only one pane shows at a time (CSS keys off `has-detail`).
 * The API only returns what this person may see: a manager their own team's tasks, a place admin
 * all of their managers' tasks, the admin everything.
 */
export default function TasksShell() {
  const { user } = useAuth()
  const { version, bump } = useNotifications()
  const open = useMatch('/tasks/:id')
  const [status, setStatus] = useState('')
  const [manager, setManager] = useState('')
  const [managers, setManagers] = useState([])
  const [tasks, setTasks] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [creating, setCreating] = useState(false)
  const canAssign = user.role === 'manager' || user.role === 'place_admin'

  const load = useCallback(() => {
    api('/api/tasks/', { params: { status, manager, page_size: 100 } })
      .then((d) => { setTasks(d.results); setError('') })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false))
  }, [status, manager])

  useEffect(() => { load() }, [load, version])
  useEffect(() => {
    if (user.role === 'place_admin') fetchAll(api, '/api/users/', { role: 'manager' }).then(setManagers).catch(() => {})
  }, [user.role])

  return (
    <div className={`split ${open ? 'has-detail' : ''}`}>
      <section className="split-list" aria-label="Tasks">
        <div className="list-head">
          <h1>Tasks</h1>
          {canAssign && (
            <button className="btn btn-primary btn-sm" onClick={() => setCreating(true)}>
              <Icon name="plus" size={16} /> New task
            </button>
          )}
        </div>
        <div className="chips" role="tablist">
          {FILTERS.map(([value, label]) => (
            <button key={value} className={`chip ${status === value ? 'on' : ''}`} onClick={() => setStatus(value)}>
              {label}
            </button>
          ))}
        </div>

        {managers.length > 0 && (
          <div className="chips" role="tablist" aria-label="Manager">
            <button className={`chip ${manager === '' ? 'on' : ''}`} onClick={() => setManager('')}>All managers</button>
            {managers.map((m) => (
              <button key={m.id} className={`chip ${manager === String(m.id) ? 'on' : ''}`} onClick={() => setManager(String(m.id))}>
                {m.display_name}
              </button>
            ))}
          </div>
        )}

        {error && <div className="form-error">{error}</div>}
        {loading ? <p className="muted pad">Loading…</p> : tasks.length === 0 ? (
          <p className="muted pad">No tasks{status ? ' with this status' : ''} yet.</p>
        ) : (
          <ul className="task-list">
            {tasks.map((t) => (
              <li key={t.id}>
                <NavLink to={`/tasks/${t.id}`} className={({ isActive }) => `task-card ${isActive ? 'active' : ''}`}>
                  <div className="task-card-top">
                    <strong className="task-title">{t.title}</strong>
                    <StatusBadge status={t.status} />
                  </div>
                  <div className="task-card-meta">
                    <PriorityTag priority={t.priority} />
                    <AssignerTag name={t.created_by.display_name} />
                    {(t.pickup_location || t.dropoff_location) && (
                      <span className="route-text">{t.pickup_location || '?'} → {t.dropoff_location || '?'}</span>
                    )}
                    {user.role !== 'helper' && <span>{t.assigned_to.display_name}</span>}
                    {(user.role === 'place_admin' || user.role === 'admin') && t.manager && (
                      <span className="tag tag-team" title="Manager whose team has this task">Team: {t.manager.display_name}</span>
                    )}
                    {user.role === 'admin' && t.place_name && <span>{t.place_name}</span>}
                    <span className="grow" />
                    <span>{fmtDateTime(t.created_at)}</span>
                  </div>
                </NavLink>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="split-detail">
        <Outlet context={{ refresh: () => { load(); bump() } }} />
        {!open && <div className="empty-detail muted">Select a task to open its chat.</div>}
      </section>

      {creating && (
        <NewTaskModal managerId={manager} onClose={() => setCreating(false)} onCreated={() => { setCreating(false); load(); bump() }} />
      )}
    </div>
  )
}
