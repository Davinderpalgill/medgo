import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { fmtDuration, fmtTime } from '../utils'

export function DateRange({ value, onChange, children }) {
  return (
    <div className="filters">
      <label className="field"><span>From</span>
        <input type="date" value={value.from} max={value.to} onChange={(e) => onChange({ ...value, from: e.target.value })} />
      </label>
      <label className="field"><span>To</span>
        <input type="date" value={value.to} min={value.from} onChange={(e) => onChange({ ...value, to: e.target.value })} />
      </label>
      {children}
    </div>
  )
}

export function Stat({ label, value, tone }) {
  return (
    <div className={`stat ${tone ? `stat-${tone}` : ''}`}>
      <div className="stat-value">{value}</div>
      <div className="stat-label">{label}</div>
    </div>
  )
}

export function Totals({ totals }) {
  return (
    <>
      <div className="stats">
        <Stat label="Assigned" value={totals.assigned} tone="assigned" />
        <Stat label="Accepted" value={totals.accepted} tone="accepted" />
        <Stat label="Rejected" value={totals.rejected} tone="rejected" />
        <Stat label="Pending" value={totals.pending} tone="pending" />
        <Stat label="Completed" value={totals.completed} tone="completed" />
      </div>
      <div className="stats stats-2">
        <Stat label="Avg. acceptance time" value={fmtDuration(totals.avg_acceptance_seconds)} />
        <Stat label="Avg. completion time" value={fmtDuration(totals.avg_completion_seconds)} />
        <Stat label="Avg. trip time (Start to End photo)" value={fmtDuration(totals.avg_travel_seconds)} />
      </div>
    </>
  )
}

/** Table on wide screens, stacked cards on phones (cells carry data-label). */
export function ResponsiveTable({ columns, rows, rowKey }) {
  return (
    <div className="table-wrap">
      <table className="table">
        <thead><tr>{columns.map((c) => <th key={c.label}>{c.label}</th>)}</tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r[rowKey] ?? 'none'}>
              {columns.map((c) => <td key={c.label} data-label={c.label}>{c.render ? c.render(r) : r[c.key]}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

/** `withManager`: show whose team each person is on (place admin and admin views). */
export const helperColumns = (withManager) => [
  { label: 'Name', key: 'name' },
  { label: 'Role', render: (r) => r.staff_role || '–' },
  ...(withManager ? [{ label: 'Manager', render: (r) => r.manager || '–' }] : []),
  { label: 'Assigned', key: 'assigned' },
  { label: 'Accepted', key: 'accepted' },
  { label: 'Rejected', key: 'rejected' },
  { label: 'Completed', key: 'completed' },
  { label: 'Avg. response', render: (r) => fmtDuration(r.avg_response_seconds) },
  { label: 'Avg. completion', render: (r) => fmtDuration(r.avg_completion_seconds) },
  { label: 'Avg. trip', render: (r) => fmtDuration(r.avg_travel_seconds) },
]

/** Where each in-progress task has got to, from the helper arrival checkpoints. */
export function OnTheMove({ tasks }) {
  const stage = (t) => {
    if (t.end_photo) return `Delivered ${fmtTime(t.end_photo.created_at)}`
    if (t.start_photo) return `Started ${fmtTime(t.start_photo.created_at)} \u00b7 heading to ${t.dropoff_location || 'drop-off'}`
    return `Heading to ${t.pickup_location || 'pick-up'}`
  }
  return (
    <section className="card">
      <h3>On the move</h3>
      {tasks.length === 0 ? <p className="muted">Nobody is carrying a task right now.</p> : (
        <ul className="move-list">
          {tasks.map((t) => (
            <li key={t.id}>
              <Link to={`/tasks/${t.id}`} className="move-row">
                <strong>{t.assigned_to.display_name}</strong>
                {t.assigned_to.staff_role_name && <span className="pill pill-assigned">{t.assigned_to.staff_role_name}</span>}
                <span className="move-title">{t.title}</span>
                <span className="muted small">{stage(t)}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

/** Search box for the dashboards; reports the text 300ms after typing stops. */
export function NameSearch({ onChange }) {
  const [text, setText] = useState('')
  useEffect(() => {
    const t = setTimeout(() => onChange(text.trim()), 300)
    return () => clearTimeout(t)
  }, [text, onChange])
  return (
    <label className="field search-field"><span>Search a person</span>
      <input type="search" value={text} onChange={(e) => setText(e.target.value)} placeholder="Name" />
    </label>
  )
}

/** Rows per place (admin) or per manager (place admin), from `data.groups`. */
export const groupColumns = (kind) => [
  { label: kind === 'place' ? 'Place' : 'Manager', key: 'name' },
  { label: 'Assigned', key: 'assigned' },
  { label: 'Accepted', key: 'accepted' },
  { label: 'Rejected', key: 'rejected' },
  { label: 'Completed', key: 'completed' },
  { label: 'Avg. acceptance', render: (r) => fmtDuration(r.avg_acceptance_seconds) },
  { label: 'Avg. completion', render: (r) => fmtDuration(r.avg_completion_seconds) },
]
