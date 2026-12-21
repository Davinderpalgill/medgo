import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api/client'
import Icon from '../components/Icon'
import NewTaskModal from '../components/NewTaskModal'
import StatusBadge, { AssignerTag, PriorityTag } from '../components/StatusBadge'
import { useNotifications } from '../notifications/NotificationsContext'
import { fetchAll, fmtDateTime, personLabel } from '../utils'

const OPEN = ['assigned', 'accepted', 'in_progress']

/** One manager under a place admin: their staff and tasks, and a button to assign a task to their team. */
export default function ManagerDetail() {
  const { id } = useParams()
  const { version, bump } = useNotifications()
  const [manager, setManager] = useState(null)
  const [staff, setStaff] = useState([])
  const [tasks, setTasks] = useState(null)
  const [error, setError] = useState('')
  const [creating, setCreating] = useState(false)

  useEffect(() => {
    setManager(null)
    api(`/api/users/${id}/`).then(setManager).catch((e) => setError(e.status === 404 ? 'This manager does not exist or is not on your team.' : e.message))
    fetchAll(api, '/api/users/', { role: 'helper', parent: id }).then(setStaff).catch(() => {})
  }, [id])

  const load = useCallback(() => {
    fetchAll(api, '/api/tasks/', { manager: id }).then(setTasks).catch((e) => setError(e.message))
  }, [id])
  useEffect(() => { load() }, [load, version])

  if (!manager) {
    return (
      <div className="page">
        <Link to="/my-place" className="back-link"><Icon name="back" /> My place</Link>
        <p className={error ? 'form-error' : 'muted'}>{error || 'Loading…'}</p>
      </div>
    )
  }

  const open = (tasks || []).filter((t) => OPEN.includes(t.status))
  const done = (tasks || []).filter((t) => !OPEN.includes(t.status))

  const row = (t) => (
    <li key={t.id}>
      <Link to={`/tasks/${t.id}`} className="task-card">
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
          <span>{personLabel(t.assigned_to)}</span>
          <span className="grow" />
          <span>{fmtDateTime(t.created_at)}</span>
        </div>
      </Link>
    </li>
  )

  return (
    <div className="page">
      <Link to="/my-place" className="back-link"><Icon name="back" /> My place</Link>
      <section className="place-hero">
        <span className="tile-icon"><Icon name="users" size={28} /></span>
        <div>
          <h1>{manager.display_name}</h1>
          <span className="tile-badge">Manager</span>
          <span className="muted small"> {manager.email}</span>
        </div>
        <button className="btn btn-primary hero-btn" onClick={() => setCreating(true)} disabled={staff.length === 0}>
          <Icon name="plus" size={18} /> New task for this team
        </button>
      </section>
      {error && <div className="form-error">{error}</div>}

      <section>
        <h3>Team ({staff.length})</h3>
        {staff.length === 0 ? <p className="muted">Nobody reports to this manager yet. Add floor staff on the People page.</p> : (
          <ul className="role-chips">
            {staff.map((p) => (
              <li key={p.id} className="role-chip"><strong>{p.display_name}</strong>
                {p.staff_role_name && <span className="muted small">{p.staff_role_name}</span>}
              </li>
            ))}
          </ul>
        )}
      </section>

      <section>
        <h3>Open tasks ({open.length})</h3>
        {tasks === null ? <p className="muted">Loading…</p> : open.length === 0
          ? <p className="muted">Nothing open for this team.</p>
          : <ul className="task-list">{open.map(row)}</ul>}
      </section>
      {done.length > 0 && (
        <section>
          <h3>Earlier ({done.length})</h3>
          <ul className="task-list">{done.map(row)}</ul>
        </section>
      )}

      {creating && (
        <NewTaskModal managerId={id} onClose={() => setCreating(false)} onCreated={() => { setCreating(false); load(); bump() }} />
      )}
    </div>
  )
}
