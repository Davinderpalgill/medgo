import { Link } from 'react-router-dom'
import { useNotifications } from '../notifications/NotificationsContext'
import { fmtDateTime } from '../utils'

export default function NotificationsPage() {
  const { items, unread, markRead, markAllRead } = useNotifications()
  return (
    <div className="page narrow">
      <div className="list-head">
        <h1>Notifications</h1>
        {unread > 0 && <button className="btn btn-sm" onClick={markAllRead}>Mark all read</button>}
      </div>
      {items.length === 0 ? <p className="muted">Nothing yet. New assignments and updates will show up here.</p> : (
        <ul className="notif-list">
          {items.map((n) => (
            <li key={n.id}>
              <Link to={n.task ? `/tasks/${n.task}` : '/tasks'} className={`notif ${n.is_read ? '' : 'unread'}`}
                onClick={() => !n.is_read && markRead(n.id)}>
                <span className="notif-text">{n.text}</span>
                <time className="muted small">{fmtDateTime(n.created_at)}</time>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
