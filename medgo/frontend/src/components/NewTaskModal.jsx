import { useEffect, useState } from 'react'
import { api } from '../api/client'
import { useAuth } from '../auth/AuthContext'
import { fetchAll, personLabel } from '../utils'
import Modal from './Modal'

const OTHER = 'other'

/** Choose a known place or type a one-off. */
function PlacePicker({ label, places, choice, onChoice, text, onText }) {
  return (
    <div className="field">
      <label>
        <span>{label}</span>
        <select value={choice} onChange={(e) => onChoice(e.target.value)}>
          <option value="">Not specified</option>
          {places.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          <option value={OTHER}>Other (type it)…</option>
        </select>
      </label>
      {choice === OTHER && <input value={text} onChange={(e) => onText(e.target.value)} maxLength={200} placeholder="Describe the place" />}
    </div>
  )
}

/**
 * Hand a task to someone on your team. The API only returns people you may assign to: a manager's own
 * staff, or (for a place admin) the staff of all their managers, which can be narrowed by manager.
 */
export default function NewTaskModal({ managerId = '', onClose, onCreated }) {
  const { user } = useAuth()
  const [helpers, setHelpers] = useState([])
  const [managers, setManagers] = useState([])
  const [places, setPlaces] = useState([])
  const [roles, setRoles] = useState([])
  const [roleFilter, setRoleFilter] = useState('')
  const [managerFilter, setManagerFilter] = useState(managerId ? String(managerId) : '')
  const [pickup, setPickup] = useState('')
  const [dropoff, setDropoff] = useState('')
  const [form, setForm] = useState({
    title: '', description: '', priority: 'normal', assigned_to: '',
    pickup_location: '', dropoff_location: '', due_at: '',
  })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    fetchAll(api, '/api/users/', { role: 'helper' }).then(setHelpers).catch((e) => setError(e.message))
    fetchAll(api, '/api/locations/').then(setPlaces).catch(() => {})
    fetchAll(api, '/api/staff-roles/').then(setRoles).catch(() => {})
    if (user.role === 'place_admin') fetchAll(api, '/api/users/', { role: 'manager' }).then(setManagers).catch(() => {})
  }, [user.role])

  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }))
  const clearPerson = () => setForm((f) => ({ ...f, assigned_to: '' }))

  const people = helpers.filter((h) => (
    (!roleFilter || String(h.staff_role) === roleFilter) && (!managerFilter || String(h.parent) === managerFilter)
  ))

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      const place = (choice, text) => (choice === OTHER ? { id: null, text: text.trim() } : { id: choice ? Number(choice) : null, text: '' })
      const from = place(pickup, form.pickup_location)
      const to = place(dropoff, form.dropoff_location)
      const body = {
        ...form, assigned_to: Number(form.assigned_to), due_at: form.due_at ? new Date(form.due_at).toISOString() : null,
        pickup: from.id, pickup_location: from.text, dropoff: to.id, dropoff_location: to.text,
      }
      await api('/api/tasks/', { method: 'POST', body })
      onCreated()
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  return (
    <Modal title="Assign a task" onClose={onClose}>
      <form onSubmit={submit} className="form">
        <label className="field"><span>Title</span>
          <input value={form.title} onChange={set('title')} maxLength={200} required autoFocus />
        </label>
        {user.role === 'place_admin' && (
          <label className="field"><span>Manager</span>
            <select value={managerFilter} onChange={(e) => { setManagerFilter(e.target.value); clearPerson() }}>
              <option value="">Any of my managers</option>
              {managers.map((m) => <option key={m.id} value={m.id}>{m.display_name}</option>)}
            </select>
          </label>
        )}
        <div className="grid-2">
          <label className="field"><span>Role</span>
            <select value={roleFilter} onChange={(e) => { setRoleFilter(e.target.value); clearPerson() }}>
              <option value="">Anyone</option>
              {roles.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
            </select>
          </label>
          <label className="field"><span>Assign to</span>
            <select value={form.assigned_to} onChange={set('assigned_to')} required>
              <option value="" disabled>{people.length ? 'Choose a person…' : 'Nobody in your team yet'}</option>
              {people.map((h) => (
                <option key={h.id} value={h.id}>
                  {personLabel(h)}{user.role === 'place_admin' && h.parent_name ? ` · ${h.parent_name}` : ''}{h.is_available ? '' : ' (off duty)'}
                </option>
              ))}
            </select>
          </label>
        </div>
        <label className="field"><span>Priority</span>
          <select value={form.priority} onChange={set('priority')}>
            <option value="low">Low</option><option value="normal">Normal</option><option value="urgent">Urgent</option>
          </select>
        </label>
        <div className="grid-2">
          <PlacePicker label="Pick-up" places={places} choice={pickup} onChoice={setPickup}
            text={form.pickup_location} onText={(v) => setForm((f) => ({ ...f, pickup_location: v }))} />
          <PlacePicker label="Drop-off" places={places} choice={dropoff} onChoice={setDropoff}
            text={form.dropoff_location} onText={(v) => setForm((f) => ({ ...f, dropoff_location: v }))} />
        </div>
        <label className="field"><span>Due (optional)</span>
          <input type="datetime-local" value={form.due_at} onChange={set('due_at')} />
        </label>
        <label className="field"><span>Details</span>
          <textarea rows={3} value={form.description} onChange={set('description')} />
        </label>
        {error && <div className="form-error" role="alert">{error}</div>}
        <div className="modal-actions">
          <button type="button" className="btn" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary" disabled={busy}>{busy ? 'Assigning…' : 'Assign task'}</button>
        </div>
      </form>
    </Modal>
  )
}
