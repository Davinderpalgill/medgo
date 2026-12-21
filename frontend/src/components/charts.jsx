import {
  Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'

export const COLORS = {
  assigned: '#2563eb', accepted: '#0d9488', rejected: '#dc2626',
  in_progress: '#d97706', completed: '#16a34a', pending: '#7c3aed',
}

const grid = <CartesianGrid strokeDasharray="3 3" stroke="var(--line)" vertical={false} />
const tick = { fontSize: 12, fill: 'var(--muted)' }

export function ChartCard({ title, children, empty }) {
  return (
    <section className="card chart-card">
      <h3>{title}</h3>
      {empty ? <p className="muted pad">No data for this selection.</p> : <div className="chart-box">{children}</div>}
    </section>
  )
}

export function StatusPie({ data }) {
  const rows = data.filter((d) => d.count > 0)
  return (
    <ResponsiveContainer width="100%" height="100%">
      <PieChart>
        <Pie data={rows} dataKey="count" nameKey="label" innerRadius="50%" outerRadius="80%" paddingAngle={2}>
          {rows.map((r) => <Cell key={r.status} fill={COLORS[r.status]} />)}
        </Pie>
        <Tooltip />
        <Legend verticalAlign="bottom" iconType="circle" />
      </PieChart>
    </ResponsiveContainer>
  )
}

export function ActivityLine({ data }) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <LineChart data={data} margin={{ left: -20, right: 8, top: 8 }}>
        {grid}
        <XAxis dataKey="date" tick={tick} tickFormatter={(d) => d.slice(5)} minTickGap={24} />
        <YAxis tick={tick} allowDecimals={false} />
        <Tooltip />
        <Legend iconType="circle" />
        {['assigned', 'accepted', 'rejected', 'completed'].map((k) => (
          <Line key={k} dataKey={k} stroke={COLORS[k]} strokeWidth={2} dot={false} />
        ))}
      </LineChart>
    </ResponsiveContainer>
  )
}

export function PeakHoursBar({ data }) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={data} margin={{ left: -20, right: 8, top: 8 }}>
        {grid}
        <XAxis dataKey="hour" tick={tick} tickFormatter={(h) => `${h}h`} interval={2} />
        <YAxis tick={tick} allowDecimals={false} />
        <Tooltip labelFormatter={(h) => `${String(h).padStart(2, '0')}:00`} />
        <Bar dataKey="count" name="Assignments" fill={COLORS.assigned} radius={[3, 3, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  )
}

export function GroupedBar({ data, xKey, keys = ['assigned', 'accepted', 'rejected', 'completed'] }) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={data} margin={{ left: -20, right: 8, top: 8 }}>
        {grid}
        <XAxis dataKey={xKey} tick={tick} interval={0} />
        <YAxis tick={tick} allowDecimals={false} />
        <Tooltip />
        <Legend iconType="circle" />
        {keys.map((k) => <Bar key={k} dataKey={k} fill={COLORS[k]} radius={[3, 3, 0, 0]} />)}
      </BarChart>
    </ResponsiveContainer>
  )
}

const PIE_SHADES = ['#dc2626', '#ea580c', '#d97706', '#ca8a04', '#9333ea', '#6b7280']
export function ReasonsPie({ data }) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <PieChart>
        <Pie data={data} dataKey="count" nameKey="reason" outerRadius="80%">
          {data.map((r, i) => <Cell key={r.reason} fill={PIE_SHADES[i % PIE_SHADES.length]} />)}
        </Pie>
        <Tooltip />
        <Legend verticalAlign="bottom" iconType="circle" />
      </PieChart>
    </ResponsiveContainer>
  )
}
