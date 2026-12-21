import { useEffect, useState } from 'react'
import { api } from '../api/client'
import { useAuth } from '../auth/AuthContext'
import { ActivityLine, ChartCard, GroupedBar, PeakHoursBar, StatusPie } from '../components/charts'
import {
  DateRange, NameSearch, OnTheMove, ResponsiveTable, Totals, groupColumns, helperColumns,
} from '../components/DashboardParts'
import { useNotifications } from '../notifications/NotificationsContext'
import { defaultRange, fetchAll } from '../utils'

/** Place admin: all of their managers' teams (narrow to one manager). Manager: their own team only. */
export default function TeamDashboard() {
  const { user } = useAuth()
  const placeAdmin = user.role === 'place_admin'
  const { version } = useNotifications()
  const [range, setRange] = useState(() => defaultRange(7))
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [moving, setMoving] = useState([])
  const [staffRole, setStaffRole] = useState('')
  const [manager, setManager] = useState('')
  const [managers, setManagers] = useState([])
  const [search, setSearch] = useState('')
  const [roles, setRoles] = useState([])

  useEffect(() => {
    fetchAll(api, '/api/staff-roles/').then(setRoles).catch(() => {})
    if (placeAdmin) fetchAll(api, '/api/users/', { role: 'manager' }).then(setManagers).catch(() => {})
  }, [placeAdmin])

  useEffect(() => {
    api('/api/tasks/', { params: { status: 'in_progress', manager, page_size: 50 } })
      .then((d) => setMoving(d.results))
      .catch(() => {})
  }, [version, manager])

  useEffect(() => {
    let stale = false // ignore a slower, older response arriving after a newer one
    api('/api/analytics/summary/', { params: { ...range, staff_role: staffRole, manager, search } })
      .then((d) => { if (!stale) { setData(d); setError('') } })
      .catch((e) => { if (!stale) setError(e.message) })
    return () => { stale = true }
  }, [range, staffRole, manager, search, version])

  const rows = data?.groups?.rows ?? []
  const title = placeAdmin ? `${data?.viewer?.place?.name ?? 'My place'} dashboard` : 'My team dashboard'

  return (
    <div className="page">
      <div className="list-head"><h1>{title}</h1></div>
      <DateRange value={range} onChange={setRange}>
        {placeAdmin && (
          <label className="field"><span>Manager</span>
            <select value={manager} onChange={(e) => setManager(e.target.value)}>
              <option value="">All managers</option>
              {managers.map((m) => <option key={m.id} value={m.id}>{m.display_name}</option>)}
            </select>
          </label>
        )}
        <label className="field"><span>Role</span>
          <select value={staffRole} onChange={(e) => setStaffRole(e.target.value)}>
            <option value="">All roles</option>
            {roles.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
          </select>
        </label>
        <NameSearch onChange={setSearch} />
      </DateRange>
      {error && <div className="form-error">{error}</div>}
      {!data ? <p className="muted pad">Loading…</p> : (
        <>
          <Totals totals={data.totals} />
          <OnTheMove tasks={moving} />
          <div className="charts">
            <ChartCard title="Task status"><StatusPie data={data.status_distribution} /></ChartCard>
            <ChartCard title="Activity over time" empty={!data.timeseries.length}><ActivityLine data={data.timeseries} /></ChartCard>
            {placeAdmin && rows.length > 0 && (
              <ChartCard title="Managers compared"><GroupedBar data={rows} xKey="name" /></ChartCard>
            )}
            <ChartCard title="Staff compared" empty={!data.helpers.length}>
              <GroupedBar data={data.helpers} xKey="name" />
            </ChartCard>
            <ChartCard title="Busy hours"><PeakHoursBar data={data.peak_hours} /></ChartCard>
          </div>
          {placeAdmin && rows.length > 0 && (
            <section className="card">
              <h3>By manager</h3>
              <ResponsiveTable rows={rows} rowKey="id" columns={groupColumns('manager')} />
            </section>
          )}
          <section className="card">
            <h3>Staff performance</h3>
            <ResponsiveTable rows={data.helpers} rowKey="id" columns={helperColumns(placeAdmin)} />
          </section>
        </>
      )}
    </div>
  )
}
