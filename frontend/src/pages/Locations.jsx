import { useCallback, useEffect, useState } from 'react'
import { api } from '../api/client'
import { useConfirm } from '../components/ConfirmDialog'
import Icon from '../components/Icon'
import Modal from '../components/Modal'
import { fetchAll } from '../utils'

/** Places (admin only). Each place has one place admin, who runs it and adds its managers. */
export default function Locations() {
  const confirm = useConfirm()
  const [places, setPlaces] = useState(null)
  const [error, setError] = useState('')
  const [editing, setEditing] = useState(null) // null | 'new' | a place being edited

  const load = useCallback(() => {
    fetchAll(api, '/api/locations/').then(setPlaces).catch((e) => setError(e.message))
  }, [])
  useEffect(() => { load() }, [load])

  const remove = async (p) => {
    const ok = await confirm({
      title: `Remove ${p.name}?`, message: 'Past tasks keep their history. The place admin keeps their account but no longer runs a place.',
      confirmLabel: 'Remove place',
    })
    if (!ok) return
    try {
      await api(`/api/locations/${p.id}/`, { method: 'DELETE' })
      load()
    } catch (e) { setError(e.message) }
  }

  return (
    <div className="page">
      <div className="list-head">
        <h1>Places</h1>
        <button className="btn btn-primary btn-sm" onClick={() => setEditing('new')}>
          <Icon name="plus" size={16} /> Add place
        </button>
      </div>
      <p className="muted small">
        Each place has one place admin. They run it and add its managers; managers add the floor staff.
        Tasks are picked up from and delivered to these places.
      </p>
      {error && <div className="form-error">{error}</div>}
      {!places ? <p className="muted pad">Loading…</p> : places.length === 0 ? (
        <p className="muted pad">No places yet. Add the places your hospital works from.</p>
      ) : (
        <ul className="place-grid">
          {places.map((p) => (
            <li key={p.id} className="card place">
              <div className="place-head">
                <span className="place-icon"><Icon name="pin" size={18} /></span>
                <strong className="place-name">{p.name}</strong>
              </div>
              <div className="place-people">
                {p.admin_name
                  ? <span className="pill pill-accepted">Place admin: {p.admin_name}</span>
                  : <span className="muted small">No place admin yet</span>}
              </div>
              {p.admin_name && <span className="muted small">{p.managers} {p.managers === 1 ? 'manager' : 'managers'}</span>}
              <div className="place-actions">
                <button className="btn btn-sm" onClick={() => setEditing(p)}>Edit</button>
                <button className="btn btn-sm btn-outline-danger" onClick={() => remove(p)}>Remove</button>
              </div>
            </li>
          ))}
        </ul>
      )}
      {editing && (
        <PlaceModal
          place={editing === 'new' ? null : editing}
          onClose={() => setEditing(null)} onSaved={() => { setEditing(null); load() }}
        />
      )}
    </div>
  )
}

function PlaceModal({ place, onClose, onSaved }) {
  const [admins, setAdmins] = useState([])
  const [form, setForm] = useState(() => ({ name: place?.name ?? '', admin: place?.admin ?? '' }))
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    fetchAll(api, '/api/users/', { role: 'place_admin' }).then(setAdmins).catch(() => {})
  }, [])

  // One person runs one place: only offer place admins who are free (or already run this one).
  const choices = admins.filter((u) => !u.place || u.place.id === place?.id)

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      await api(place ? `/api/locations/${place.id}/` : '/api/locations/', {
        method: place ? 'PATCH' : 'POST',
        body: { name: form.name.trim(), admin: form.admin ? Number(form.admin) : null },
      })
      onSaved()
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  return (
    <Modal title={place ? `Edit ${place.name}` : 'Add a place'} onClose={onClose}>
      <form className="form" onSubmit={submit}>
        <label className="field"><span>Name</span>
          <input value={form.name} onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))}
            maxLength={120} required autoFocus placeholder="e.g. Ward 4, ICU, Pharmacy counter" />
        </label>
        <label className="field"><span>Place admin</span>
          <select value={form.admin} onChange={(e) => setForm((f) => ({ ...f, admin: e.target.value }))}>
            <option value="">No place admin yet</option>
            {choices.map((u) => <option key={u.id} value={u.id}>{u.display_name} ({u.email})</option>)}
          </select>
        </label>
        <p className="muted small">
          {choices.length === 0
            ? 'Every place admin already runs a place. Add a new one on the People page (Account type: Place admin).'
            : 'You can also add a new place admin on the People page and choose this place there.'}
        </p>
        {error && <div className="form-error" role="alert">{error}</div>}
        <div className="modal-actions">
          <button type="button" className="btn" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary" disabled={busy || !form.name.trim()}>
            {busy ? 'Saving…' : place ? 'Save changes' : 'Add place'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
