export const STATUS_LABEL = {
  assigned: 'Assigned',
  accepted: 'Accepted',
  rejected: 'Rejected',
  in_progress: 'In progress',
  completed: 'Completed',
}

export function fmtDuration(seconds) {
  if (seconds == null) return '–'
  if (seconds < 60) return `${seconds}s`
  const m = Math.round(seconds / 60)
  if (m < 60) return `${m}m`
  const h = Math.floor(m / 60)
  return `${h}h ${m % 60}m`
}

export const fmtTime = (iso) =>
  new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })

export function fmtDateTime(iso) {
  if (!iso) return '–'
  const d = new Date(iso)
  const sameDay = d.toDateString() === new Date().toDateString()
  return sameDay ? fmtTime(iso) : `${d.toLocaleDateString([], { month: 'short', day: 'numeric' })}, ${fmtTime(iso)}`
}

export const fmtClock = (secs) => `${Math.floor(secs / 60)}:${String(secs % 60).padStart(2, '0')}`

export const isoDate = (d) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10)

export function defaultRange(days = 30) {
  const to = new Date()
  const from = new Date(to)
  from.setDate(to.getDate() - (days - 1))
  return { from: isoDate(from), to: isoDate(to) }
}

/** Fetch every page of a DRF list endpoint (used for small lookups like helpers). */
export async function fetchAll(api, path, params = {}) {
  const out = []
  let page = 1
  for (;;) {
    const data = await api(path, { params: { ...params, page, page_size: 200 } })
    out.push(...data.results)
    if (!data.next) return out
    page += 1
  }
}

/** Date + time with seconds, for photo stamps. */
export function fmtStamp(iso) {
  const d = new Date(iso)
  return `${d.toLocaleDateString([], { day: 'numeric', month: 'short' })}, ${d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}`
}

/** Label for a person: their name plus job title when they have one. */
export const personLabel = (p) => (p.staff_role_name ? `${p.display_name} \u00b7 ${p.staff_role_name}` : p.display_name)
