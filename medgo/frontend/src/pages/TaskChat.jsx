import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useOutletContext, useParams } from 'react-router-dom'
import { api } from '../api/client'
import { useAuth } from '../auth/AuthContext'
import Icon from '../components/Icon'
import Composer from '../components/chat/Composer'
import MessageBubble from '../components/chat/MessageBubble'
import Modal from '../components/Modal'
import RouteFlow from '../components/RouteFlow'
import StatusBadge, { AssignerTag, PriorityTag } from '../components/StatusBadge'
import { useSocket } from '../hooks/useSocket'
import { fetchAll, personLabel } from '../utils'

export default function TaskChat() {
  const { id } = useParams()
  const { user } = useAuth()
  const { refresh } = useOutletContext()
  const [task, setTask] = useState(null)
  const [messages, setMessages] = useState([])
  const [error, setError] = useState('')
  const [dialog, setDialog] = useState(null) // 'reject' | 'reassign'
  const [acting, setActing] = useState(false)
  const bottom = useRef(null)

  const load = useCallback(async () => {
    try {
      const [t, m] = await Promise.all([api(`/api/tasks/${id}/`), api(`/api/tasks/${id}/messages/`)])
      setTask(t)
      setMessages(m)
      setError('')
    } catch (e) {
      setTask(null)
      setError(e.status === 404 ? 'This task does not exist or you do not have access to it.' : e.message)
    }
  }, [id])

  useEffect(() => {
    setTask(null)
    setMessages([])
    load()
  }, [load])

  useSocket(
    `/ws/tasks/${id}/`,
    (event, data) => {
      if (event === 'message.created') {
        setMessages((prev) => (prev.some((m) => m.id === data.id) ? prev : [...prev, data]))
      } else if (event === 'task.updated') {
        setTask((prev) => ({ ...prev, ...data }))
        refresh()
      }
    },
    { onOpen: (reconnected) => reconnected && load() }, // catch up on anything missed while offline
  )

  useEffect(() => {
    bottom.current?.scrollIntoView({ block: 'end' })
  }, [messages.length])

  const send = async (msg) => {
    let sent
    if (msg.file) {
      const form = new FormData()
      Object.entries(msg).forEach(([k, v]) => form.append(k, v))
      sent = await api(`/api/tasks/${id}/messages/`, { method: 'POST', form })
    } else {
      sent = await api(`/api/tasks/${id}/messages/`, { method: 'POST', body: msg })
    }
    setMessages((prev) => (prev.some((m) => m.id === sent.id) ? prev : [...prev, sent]))
  }

  const act = async (action, body) => {
    setActing(true)
    setError('')
    try {
      const updated = await api(`/api/tasks/${id}/${action}/`, { method: 'POST', body })
      setTask((prev) => ({ ...prev, ...updated }))
      setDialog(null)
      refresh()
    } catch (e) {
      setError(e.message)
    } finally {
      setActing(false)
    }
  }

  if (!task) {
    return (
      <div className="chat-empty">
        <Link to="/tasks" className="back-link"><Icon name="back" /> Tasks</Link>
        <p className={error ? 'form-error' : 'muted'}>{error || 'Loading…'}</p>
      </div>
    )
  }

  const mine = user.id === task.assigned_to.id
  const helperActions = user.role === 'helper' && mine
  const closed = task.status === 'completed'
  // The photos move the task along: Start (once, after accepting) begins it, End finishes it.
  const canStart = helperActions && task.status === 'accepted'
  const canEnd = helperActions && task.status === 'in_progress'

  return (
    <div className="chat">
      <header className="chat-head">
        <Link to="/tasks" className="icon-btn back-btn" aria-label="Back to tasks"><Icon name="back" /></Link>
        <div className="chat-head-main">
          <h2>{task.title}</h2>
          <div className="chat-sub">
            <StatusBadge status={task.status} />
            <PriorityTag priority={task.priority} />
            <AssignerTag name={task.created_by.display_name} />
            {(user.role === 'admin' || user.role === 'place_admin') && task.manager && (
              <span className="tag tag-team" title="Manager whose team has this task">Team: {task.manager.display_name}</span>
            )}
            {user.role !== 'helper' && <span>To {task.assigned_to.display_name}{task.assigned_to.staff_role_name ? ` (${task.assigned_to.staff_role_name})` : ''}</span>}
          </div>
        </div>
      </header>

      <div className="actions">
        {helperActions && task.status === 'assigned' && (
          <>
            <button className="btn btn-primary" disabled={acting} onClick={() => act('accept')}>Accept</button>
            <button className="btn btn-danger" disabled={acting} onClick={() => setDialog('reject')}>Reject</button>
          </>
        )}
        {(user.role === 'manager' || user.role === 'place_admin') && task.status === 'rejected' && (
          <button className="btn btn-primary" disabled={acting} onClick={() => setDialog('reassign')}>Reassign…</button>
        )}
        {error && <span className="form-error inline">{error}</span>}
      </div>

      <RouteFlow task={task} canStart={canStart} canEnd={canEnd} />

      <div className="thread" aria-live="polite">
        {messages.map((m) => <MessageBubble key={m.id} message={m} mine={m.sender?.id === user.id} />)}
        <div ref={bottom} />
      </div>

      <Composer onSend={send} disabled={user.role === 'admin'} canStart={canStart} canEnd={canEnd} />
      {user.role === 'admin' && <p className="muted center small">Admins can view conversations but not post.</p>}
      {closed && <p className="muted center small">This task is completed. You can still message here.</p>}

      {dialog === 'reject' && <RejectDialog busy={acting} onClose={() => setDialog(null)} onSubmit={(reason) => act('reject', { reason })} />}
      {dialog === 'reassign' && (
        <ReassignDialog busy={acting} currentId={task.assigned_to.id} onClose={() => setDialog(null)}
          onSubmit={(helper) => act('reassign', { assigned_to: helper })} />
      )}
    </div>
  )
}

function RejectDialog({ onClose, onSubmit, busy }) {
  const [reason, setReason] = useState('')
  return (
    <Modal title="Reject this task" onClose={onClose}>
      <form className="form" onSubmit={(e) => { e.preventDefault(); onSubmit(reason.trim()) }}>
        <label className="field"><span>Reason (required)</span>
          <textarea rows={3} value={reason} onChange={(e) => setReason(e.target.value)} required autoFocus
            placeholder="e.g. On another urgent task" />
        </label>
        <div className="modal-actions">
          <button type="button" className="btn" onClick={onClose}>Cancel</button>
          <button className="btn btn-danger" disabled={busy || !reason.trim()}>Reject task</button>
        </div>
      </form>
    </Modal>
  )
}

function ReassignDialog({ onClose, onSubmit, busy, currentId }) {
  const [helpers, setHelpers] = useState([])
  const [choice, setChoice] = useState('')
  useEffect(() => { fetchAll(api, '/api/users/', { role: 'helper' }).then(setHelpers).catch(() => {}) }, [])
  return (
    <Modal title="Reassign task" onClose={onClose}>
      <form className="form" onSubmit={(e) => { e.preventDefault(); onSubmit(Number(choice)) }}>
        <label className="field"><span>New helper</span>
          <select value={choice} onChange={(e) => setChoice(e.target.value)} required>
            <option value="" disabled>Choose a helper…</option>
            {helpers.filter((h) => h.id !== currentId).map((h) => <option key={h.id} value={h.id}>{personLabel(h)}{h.parent_name ? ` (${h.parent_name}'s team)` : ''}</option>)}
          </select>
        </label>
        <div className="modal-actions">
          <button type="button" className="btn" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary" disabled={busy || !choice}>Reassign</button>
        </div>
      </form>
    </Modal>
  )
}
