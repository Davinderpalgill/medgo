import { useCallback, useEffect, useState } from 'react'
import { api } from '../api/client'
import { useAuth } from '../auth/AuthContext'
import { useConfirm } from '../components/ConfirmDialog'
import Icon from '../components/Icon'
import Modal from '../components/Modal'
import { ResponsiveTable } from '../components/DashboardParts'
import { fetchAll } from '../utils'

const ACCOUNT = { admin: 'Admin', place_admin: 'Place admin', manager: 'Manager' }
const roleOf = (u) => ACCOUNT[u.role] || u.staff_role_name || '–'
const PILL = { admin: 'pill-completed', place_admin: 'pill-in_progress', manager: 'pill-assigned' }

/**
 * Admin → place admin → manager → floor staff. Everyone sees and adds the people below them:
 * the admin adds place admins (choosing their place), a place admin adds managers and floor staff,
 * a manager adds floor staff.
 */
export default function People() {
  const { user } = useAuth()
  const confirm = useConfirm()
  const admin = user.role === 'admin'
  const placeAdmin = user.role === 'place_admin'
  const [people, setPeople] = useState(null)
  const [roles, setRoles] = useState([])
  const [places, setPlaces] = useState([])
  const [managers, setManagers] = useState([])
  const [placeAdmins, setPlaceAdmins] = useState([])
  const [filter, setFilter] = useState({ role: '', staff_role: '', place: '', parent: '' })
  const [error, setError] = useState('')
  const [editing, setEditing] = useState(null) // null | 'new' | a person
  const [invite, setInvite] = useState(null) // { person, email, link } to show once

  const loadRoles = useCallback(() => fetchAll(api, '/api/staff-roles/').then(setRoles).catch((e) => setError(e.message)), [])
  const loadPeople = useCallback(() => {
    fetchAll(api, '/api/users/', filter).then(setPeople).catch((e) => setError(e.message))
  }, [filter])
  const loadAbove = useCallback(() => {
    if (admin) {
      fetchAll(api, '/api/locations/').then(setPlaces).catch(() => {})
      fetchAll(api, '/api/users/', { role: 'place_admin' }).then(setPlaceAdmins).catch(() => {})
    }
    if (admin || placeAdmin) fetchAll(api, '/api/users/', { role: 'manager' }).then(setManagers).catch(() => {})
  }, [admin, placeAdmin])

  useEffect(() => { loadRoles() }, [loadRoles])
  useEffect(() => { loadPeople() }, [loadPeople])
  useEffect(() => { loadAbove() }, [loadAbove])

  const remove = async (p) => {
    const ok = await confirm({
      title: `Remove ${p.display_name}?`,
      message: 'They can no longer sign in. Their task history stays.',
      confirmLabel: 'Remove',
    })
    if (!ok) return
    try {
      await api(`/api/users/${p.id}/`, { method: 'DELETE' })
      setError('')
      loadPeople()
      loadRoles()
      loadAbove()
    } catch (e) { setError(e.message) }
  }

  const sendInvite = async (p) => {
    try {
      const res = await api(`/api/users/${p.id}/invite/`, { method: 'POST' })
      setInvite({ person: p.display_name, email: p.email, link: res.setup_link })
    } catch (e) { setError(e.message) }
  }

  const set = (k) => (e) => setFilter((f) => ({ ...f, [k]: e.target.value }))

  const columns = [
    { label: 'Name', key: 'display_name' },
    { label: 'Email', render: (p) => (
      <span>{p.email}{!p.has_password && <span className="pill pill-assigned pending-pill">Not signed in yet</span>}</span>
    ) },
    { label: 'Role', render: (p) => <span className={`pill ${PILL[p.role] || 'pill-accepted'}`}>{roleOf(p)}</span> },
    { label: 'Reports to', render: (p) => p.parent_name || '–' },
    ...(admin ? [{ label: 'Place', render: (p) => p.place?.name || '–' }] : []),
    { label: 'Team', render: (p) => (p.role === 'place_admin' || p.role === 'manager' ? p.team_count : '–') },
    {
      label: '',
      render: (p) => p.id === user.id ? '' : (
        <span className="row-actions">
          <button className="btn btn-sm" onClick={() => sendInvite(p)}>{p.has_password ? 'Reset password' : 'Setup link'}</button>
          <button className="btn btn-sm" onClick={() => setEditing(p)}>Edit</button>
          <button className="btn btn-sm btn-outline-danger" onClick={() => remove(p)}>Remove</button>
        </span>
      ),
    },
  ]

  return (
    <div className="page">
      <div className="list-head">
        <h1>People</h1>
        <button className="btn btn-primary btn-sm" onClick={() => setEditing('new')}>
          <Icon name="plus" size={16} /> Add person
        </button>
      </div>
      <p className="muted small">
        {admin && 'Add a place admin for each place; they add their managers, and managers add the floor staff.'}
        {placeAdmin && 'Add managers, and floor staff under each manager. Each manager only sees their own team.'}
        {user.role === 'manager' && 'Add the floor staff on your team. Only you and your place admin can see them.'}
      </p>
      {error && <div className="form-error">{error}</div>}

      {admin && <RolesCard roles={roles} onChanged={() => { loadRoles(); loadPeople() }} onError={setError} />}

      <div className="filters">
        {(admin || placeAdmin) && (
          <label className="field"><span>Account type</span>
            <select value={filter.role} onChange={set('role')}>
              <option value="">Everyone</option>
              {admin && <option value="place_admin">Place admins</option>}
              <option value="manager">Managers</option>
              <option value="helper">Floor staff</option>
            </select>
          </label>
        )}
        <label className="field"><span>Role</span>
          <select value={filter.staff_role} onChange={set('staff_role')}>
            <option value="">All roles</option>
            {roles.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
          </select>
        </label>
        {admin && (
          <label className="field"><span>Place</span>
            <select value={filter.place} onChange={set('place')}>
              <option value="">All places</option>
              {places.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
          </label>
        )}
        {placeAdmin && (
          <label className="field"><span>Manager</span>
            <select value={filter.parent} onChange={set('parent')}>
              <option value="">All managers</option>
              {managers.map((m) => <option key={m.id} value={m.id}>{m.display_name}</option>)}
            </select>
          </label>
        )}
      </div>

      <section className="card">
        {!people ? <p className="muted">Loading…</p> : people.length === 0
          ? <p className="muted">Nobody here yet.</p>
          : <ResponsiveTable rows={people} rowKey="id" columns={columns} />}
      </section>

      {editing && (
        <PersonModal
          actor={user} person={editing === 'new' ? null : editing} roles={roles} places={places}
          managers={managers} placeAdmins={placeAdmins}
          onClose={() => setEditing(null)}
          onSaved={(saved) => {
            setEditing(null); loadPeople(); loadRoles(); loadAbove()
            if (saved?.setup_link) setInvite({ person: saved.display_name, email: saved.email, link: saved.setup_link })
          }}
        />
      )}
      {invite && <SetupLinkDialog invite={invite} onClose={() => setInvite(null)} />}
    </div>
  )
}

/** The job titles floor staff can be given. Only admins see this card. */
function RolesCard({ roles, onChanged, onError }) {
  const [name, setName] = useState('')

  const add = async (e) => {
    e.preventDefault()
    try {
      await api('/api/staff-roles/', { method: 'POST', body: { name: name.trim() } })
      setName('')
      onChanged()
    } catch (err) { onError(err.message) }
  }
  const remove = async (r) => {
    try {
      await api(`/api/staff-roles/${r.id}/`, { method: 'DELETE' })
      onChanged()
    } catch (err) { onError(err.message) }
  }

  return (
    <section className="card">
      <h3>Staff roles</h3>
      <p className="muted small">Only admins define these. Managers and place admins pick from this list when adding floor staff, and dashboards can be filtered by them.</p>
      <ul className="role-chips">
        {roles.map((r) => (
          <li key={r.id} className="role-chip">
            <strong>{r.name}</strong><span className="muted small">{r.people}</span>
            <button className="chip-x" aria-label={`Remove role ${r.name}`} onClick={() => remove(r)}><Icon name="x" size={14} /></button>
          </li>
        ))}
      </ul>
      <form className="role-add" onSubmit={add}>
        <input value={name} onChange={(e) => setName(e.target.value)} placeholder="New role, e.g. Porter" maxLength={60} aria-label="New role name" />
        <button className="btn btn-sm btn-primary" disabled={!name.trim()}>Add role</button>
      </form>
    </section>
  )
}

function PersonModal({ actor, person, roles, places, managers, placeAdmins, onClose, onSaved }) {
  const editing = Boolean(person)
  const admin = actor.role === 'admin'
  const placeAdminActor = actor.role === 'place_admin'
  const [form, setForm] = useState(() => ({
    role: person?.role ?? (admin ? 'place_admin' : placeAdminActor ? 'manager' : 'helper'),
    staff_role: person?.staff_role ?? '', parent: person?.parent ?? '', place_id: person?.place?.id ?? '',
    email: person?.email ?? '', first_name: person?.first_name ?? '', last_name: person?.last_name ?? '',
    phone: person?.phone ?? '',
  }))
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }))
  const role = form.role
  const canPickType = (admin && person?.role !== 'admin') || (placeAdminActor && !editing)
  // Whoever the person reports to: chosen here by the admin, fixed to the actor otherwise.
  const needsManager = role === 'helper' && actor.role !== 'manager'
  const needsPlaceAdmin = role === 'manager' && admin
  // One place admin per place: only places with nobody in charge (or this person's own place).
  const freePlaces = places.filter((p) => !p.admin || p.admin === person?.id)

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    setError('')
    const body = {
      first_name: form.first_name.trim(), last_name: form.last_name.trim(), phone: form.phone.trim(),
      email: form.email.trim(),
      ...(role === 'helper' && { staff_role: Number(form.staff_role) }),
      ...(needsManager && { parent: Number(form.parent) }),
      ...(needsPlaceAdmin && { parent: Number(form.parent) }),
      ...(canPickType && { role }),
      ...(admin && role === 'place_admin' && form.place_id && { place_id: Number(form.place_id) }),
    }
    try {
      const saved = await api(editing ? `/api/users/${person.id}/` : '/api/users/', { method: editing ? 'PATCH' : 'POST', body })
      onSaved(saved)
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  return (
    <Modal title={editing ? `Edit ${person.display_name}` : 'Add a person'} onClose={onClose}>
      <form className="form" onSubmit={submit}>
        {canPickType && (
          <label className="field"><span>Account type</span>
            <select value={role} onChange={(e) => setForm((f) => ({ ...f, role: e.target.value, parent: '' }))}>
              {admin && <option value="place_admin">Place admin (runs one place)</option>}
              <option value="manager">Manager (runs a team)</option>
              <option value="helper">Floor staff (Helper, Courier, Wardboy …)</option>
            </select>
          </label>
        )}
        {admin && role === 'place_admin' && (
          <label className="field"><span>Place they run</span>
            <select value={form.place_id} onChange={set('place_id')} required>
              <option value="" disabled>{freePlaces.length ? 'Choose a place…' : 'Every place already has an admin'}</option>
              {freePlaces.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
          </label>
        )}
        {needsPlaceAdmin && (
          <label className="field"><span>Reports to (place admin)</span>
            <select value={form.parent} onChange={set('parent')} required>
              <option value="" disabled>Choose a place admin…</option>
              {placeAdmins.map((p) => <option key={p.id} value={p.id}>{p.display_name}{p.place ? ` · ${p.place.name}` : ''}</option>)}
            </select>
          </label>
        )}
        {needsManager && (
          <label className="field"><span>Reports to (manager)</span>
            <select value={form.parent} onChange={set('parent')} required>
              <option value="" disabled>{managers.length ? 'Choose a manager…' : 'Add a manager first'}</option>
              {managers.map((m) => <option key={m.id} value={m.id}>{m.display_name}{admin && m.place ? ` · ${m.place.name}` : ''}</option>)}
            </select>
          </label>
        )}
        {role === 'helper' && (
          <label className="field"><span>Role</span>
            <select value={form.staff_role} onChange={set('staff_role')} required>
              <option value="" disabled>Choose a role…</option>
              {roles.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
            </select>
          </label>
        )}
        {actor.role === 'manager' && <p className="muted small">They will join your team.</p>}
        {placeAdminActor && role === 'manager' && <p className="muted small">They will report to you.</p>}
        <div className="grid-2">
          <label className="field"><span>First name</span><input value={form.first_name} onChange={set('first_name')} required /></label>
          <label className="field"><span>Last name</span><input value={form.last_name} onChange={set('last_name')} /></label>
        </div>
        <div className="grid-2">
          <label className="field"><span>Email (they sign in with this)</span>
            <input type="email" value={form.email} onChange={set('email')} autoCapitalize="none" required />
          </label>
          <label className="field"><span>Phone</span><input value={form.phone} onChange={set('phone')} inputMode="tel" /></label>
        </div>
        {!editing && <p className="muted small">They get a link by email to choose their own password the first time they sign in.</p>}
        {error && <div className="form-error" role="alert">{error}</div>}
        <div className="modal-actions">
          <button type="button" className="btn" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary" disabled={busy}>{busy ? 'Saving…' : editing ? 'Save changes' : 'Add person'}</button>
        </div>
      </form>
    </Modal>
  )
}

/** Shown once after adding someone or asking for a new link: the page where they choose a password. */
function SetupLinkDialog({ invite, onClose }) {
  const [copied, setCopied] = useState(false)
  const copy = async () => {
    try { await navigator.clipboard.writeText(invite.link); setCopied(true) } catch { /* select the text by hand */ }
  }
  return (
    <Modal title="Setup link" onClose={onClose}>
      <div className="form">
        <p>Send this to <strong>{invite.person}</strong> so they can choose a password and sign in with <strong>{invite.email}</strong>. It was also emailed to them, works once and expires in 3 days.</p>
        <input className="link-box" readOnly value={invite.link} onFocus={(e) => e.target.select()} aria-label="Setup link" />
        <div className="modal-actions">
          <button className="btn" onClick={onClose}>Done</button>
          <button className="btn btn-primary" onClick={copy}>{copied ? 'Copied' : 'Copy link'}</button>
        </div>
      </div>
    </Modal>
  )
}
