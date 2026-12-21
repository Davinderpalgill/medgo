import { useState } from 'react'
import { mediaUrl } from '../../api/client'
import { fmtStamp, fmtTime } from '../../utils'
import Icon from '../Icon'
import AudioPlayer from './AudioPlayer'

const TAG_LABEL = { start: 'Start', end: 'End' }
const TAG_DONE = { start: 'Started', end: 'Ended' }

/** Start / End badge with the server-side timestamp, drawn over the photo. */
function PhotoBadge({ message }) {
  if (!message.tag) return null
  return (
    <span className={`photo-badge photo-badge-${message.tag}`}>
      <strong><Icon name={message.tag === 'start' ? 'play' : 'check'} size={13} /> {TAG_DONE[message.tag]}</strong>
      <small>{fmtStamp(message.created_at)}</small>
    </span>
  )
}

export default function MessageBubble({ message, mine }) {
  const [zoom, setZoom] = useState(false)

  if (message.kind === 'system') {
    return <div className="msg-system">{message.body}</div>
  }
  return (
    <div className={`msg ${mine ? 'msg-mine' : 'msg-theirs'}${message.tag ? ` msg-${message.tag}` : ''}`}>
      {!mine && <div className="msg-author">{message.sender?.display_name}</div>}
      {message.kind === 'text' && <p className="msg-text">{message.body}</p>}
      {message.kind === 'voice' && <AudioPlayer src={mediaUrl(message.file_url)} duration={message.duration_sec || 0} />}
      {message.kind === 'photo' && (
        <>
          <div className="photo-wrap">
            <img
              className="msg-photo" src={mediaUrl(message.file_url)} alt={message.tag ? `${TAG_LABEL[message.tag]} photo` : 'Photo'}
              loading="lazy" onClick={() => setZoom(true)}
            />
            <PhotoBadge message={message} />
          </div>
          {zoom && (
            <div className="lightbox" onClick={() => setZoom(false)} role="presentation">
              <div className="photo-wrap photo-wrap-large">
                <img src={mediaUrl(message.file_url)} alt="Photo, enlarged" />
                <PhotoBadge message={message} />
              </div>
            </div>
          )}
        </>
      )}
      <time className="msg-time">{fmtTime(message.created_at)}</time>
    </div>
  )
}
