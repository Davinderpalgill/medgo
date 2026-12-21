import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { useAuth } from '../auth/AuthContext'
import Icon from '../components/Icon'
import { useNotifications } from '../notifications/NotificationsContext'
import { fetchAll } from '../utils'

const OPEN = ['assigned', 'accepted', 'in_progress']

/** A place admin's home: their place and one tile per manager, each opening that manager's team. */
export default function MyPlace() {
  const { user } = useAuth()
  const { version } = useNotifications()
  const [place, setPlace] = useState(undefined) // undefined = loading, null = none yet
  const [managers, setManagers] = useState(null)
  const [tasks, setTasks] = useState([])
  const [error, setError] = useState('')

  useEffect(() => {
    fetchAll(api, '/api/locations/', { mine: 1 }).then((rows) => setPlace(rows[0] ?? null)).catch((e) => setError(e.message))
    fetchAll(api, '/api/users/', { role: 'manager' }).then(setManagers).catch((e) => setError(e.message))
  }, [])
  useEffect(() => {
    fetchAll(api, '/api/tasks/').then(setTasks).catch(() => {})
  }, [version])

  const stats = (manager) => {
    const mine = tasks.filter((t) => t.manager?.id === manager.id)
    return {
      open: mine.filter((t) => OPEN.includes(t.status)).length,
      moving: mine.filter((t) => t.status === 'in_progress').length,
    }
  }

  return (
    <div className="page">
      <section className="place-hero">
        <span className="tile-icon"><Icon name="pin" size={28} /></span>
        <div>
          <h1>{place === undefined ? 'My place' : place ? place.name : 'No place yet'}</h1>
          <span className="tile-badge">You are the place admin</span>
          <span className="muted small"> {user.display_name}</span>
        </div>
        <Link to="/people" className="btn btn-primary hero-btn"><Icon name="plus" size={18} /> Add a manager</Link>
      </section>
      {error && <div className="form-error">{error}</div>}

      {place === null && (
        <div className="card">
          <p><strong>You have not been put in charge of a place yet.</strong></p>
          <p className="muted small">The admin does this on the Places page. Until then there are no managers or tasks here.</p>
        </div>
      )}

      <h3>Managers</h3>
      {!managers ? <p className="muted pad">Loading…</p> : managers.length === 0 ? (
        <div className="card">
          <p><strong>No managers yet.</strong></p>
          <p className="muted small">Add a manager on the People page, then add the floor staff who report to them.</p>
        </div>
      ) : (
        <ul className="tile-grid">
          {managers.map((m) => {
            const s = stats(m)
            return (
              <li key={m.id}>
                <Link to={`/my-place/managers/${m.id}`} className="tile">
                  <span className="tile-icon"><Icon name="users" size={26} /></span>
                  <strong className="tile-name">{m.display_name}</strong>
                  <span className="tile-badge">Manager</span>
                  <span className="muted small">{m.team_count} {m.team_count === 1 ? 'person' : 'people'} on their team</span>
                  <span className="tile-stats">
                    <span><b>{s.open}</b> open</span>
                    <span><b>{s.moving}</b> in progress</span>
                  </span>
                </Link>
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}
