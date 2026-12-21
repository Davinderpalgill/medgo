import { STATUS_LABEL } from '../utils'

export default function StatusBadge({ status }) {
  return <span className={`pill pill-${status}`}>{STATUS_LABEL[status] ?? status}</span>
}

/** Who assigned the task, shown as a tag next to the priority. */
export function AssignerTag({ name }) {
  return <span className="tag tag-by" title="Assigned by">By {name}</span>
}

export function PriorityTag({ priority }) {
  if (priority === 'normal') return null
  return <span className={`tag tag-${priority}`}>{priority}</span>
}
