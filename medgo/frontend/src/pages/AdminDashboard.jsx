import { useEffect, useState } from 'react'
import { api } from '../api/client'
import {
  ActivityLine, ChartCard, GroupedBar, PeakHoursBar, ReasonsPie, StatusPie,
} from '../components/charts'
import { DateRange, NameSearch, ResponsiveTable, Totals, groupColumns, helperColumns } from '../components/DashboardParts'
import { useNotifications } from '../notifications/NotificationsContext'
import { defaultRange, fetchAll } from '../utils'

export default function AdminDashboard() {
  const { version } = useNotifications()
  const [range, setRange] = useState(() => defaultRange(30))
  const [place, setPlace] = useState('')
  const [places, setPlaces] = useState([])
  const [staffRole, setStaffRole] = useState('')
  const [search, setSearch] = useState('')
  const [roles, setRoles] = useState([])
  const [data, setData] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    fetchAll(api, '/api/locations/').then(setPlaces).catch(() => {})
    fetchAll(api, '/api/staff-roles/').then(setRoles).catch(() => {})
  }, [])

  useEffect(() => {
    let stale = false // ignore a slower, older response arriving after a newer one
    api('/api/analytics/summary/', { params: { ...range, place, staff_role: staffRole, search } })
      .then((d) => { if (!stale) { setData(d); setError('') } })
      .catch((e) => { if (!stale) setError(e.message) })
    return () => { stale = true }
  }, [range, place, staffRole, search, version])

  const rows = data?.groups?.rows ?? []

  return (
    <div className="page">
      <div className="list-head"><h1>Hospital analytics</h1></div>
      <DateRange value={range} onChange={setRange}>
        <label className="field"><span>Place</span>
          <select value={place} onChange={(e) => setPlace(e.target.value)}>
            <option value="">All places</option>
            {places.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        </label>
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
          <div className="charts">
            <ChartCard title="Activity over time" empty={!data.timeseries.length}><ActivityLine data={data.timeseries} /></ChartCard>
            <ChartCard title="Task status"><StatusPie data={data.status_distribution} /></ChartCard>
            <ChartCard title="Busiest places" empty={!(data.busiest ?? []).length}>
              <GroupedBar data={data.busiest ?? []} xKey="name" />
            </ChartCard>
            <ChartCard title="Peak hours"><PeakHoursBar data={data.peak_hours} /></ChartCard>
            <ChartCard title="Rejection reasons" empty={!data.rejection_reasons.length}>
              <ReasonsPie data={data.rejection_reasons} />
            </ChartCard>
          </div>
          <section className="card">
            <h3>By place</h3>
            <ResponsiveTable rows={rows} rowKey="id" columns={groupColumns('place')} />
          </section>
          <section className="card">
            <h3>People</h3>
            <ResponsiveTable rows={data.helpers} rowKey="id" columns={helperColumns(true)} />
          </section>
        </>
      )}
    </div>
  )
}
