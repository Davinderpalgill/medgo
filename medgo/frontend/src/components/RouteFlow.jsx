import { mediaUrl } from '../api/client'
import { STATUS_LABEL, fmtStamp } from '../utils'
import Icon from './Icon'

/**
 * Source -> helper -> destination. The Start photo lights up the source and the End photo lights up
 * the destination, each with its server timestamp and a thumbnail.
 */
export default function RouteFlow({ task, canStart, canEnd }) {
  const { start_photo: start, end_photo: end } = task
  const active = task.status === 'accepted' || task.status === 'in_progress'

  const node = (label, place, photo, current, tag) => (
    <div className={`flow-node ${photo ? 'done' : current ? 'current' : ''}`}>
      <span className="flow-icon"><Icon name={photo ? 'check' : 'pin'} size={20} /></span>
      <span className="flow-label">{label}</span>
      <strong className="flow-place">{place || 'Not specified'}</strong>
      <span className="flow-state small">
        {photo ? `${tag} photo · ${fmtStamp(photo.created_at)}` : current ? `Waiting for the ${tag} photo` : 'Not reached yet'}
      </span>
      {photo?.file_url && <img className="flow-thumb" src={mediaUrl(photo.file_url)} alt={`${tag} photo`} />}
    </div>
  )

  const linkState = end ? 'done' : start && active ? 'active' : ''
  const chip = end ? 'Delivered' : start ? 'On the way' : STATUS_LABEL[task.status]
  return (
    <section className="arrivals" aria-label="Route">
      <div className="flow" role="img" aria-label={`Route from ${task.pickup_location || 'source'} to ${task.dropoff_location || 'destination'}`}>
        {node('Source', task.pickup_location, start, active && !start, 'Start')}
        <div className={`flow-link ${linkState}`}>
          <span className="flow-line" aria-hidden="true" />
          <span className="flow-chip">
            <strong>{task.assigned_to.display_name}</strong>
            <small>{task.assigned_to.staff_role_name ? `${task.assigned_to.staff_role_name} · ${chip}` : chip}</small>
          </span>
        </div>
        {node('Destination', task.dropoff_location, end, active && Boolean(start) && !end, 'End')}
      </div>
      {canStart && (
        <p className="small hint">At the pick-up, tap the camera in the chat, take a photo and choose <b>Start</b>. That starts the task.</p>
      )}
      {canEnd && (
        <p className="small hint">At the drop-off, tap the camera, take a photo and choose <b>End</b>. That completes the task.</p>
      )}
    </section>
  )
}
