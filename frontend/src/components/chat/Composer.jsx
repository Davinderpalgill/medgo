import { useState } from 'react'
import Icon from '../Icon'
import CameraCapture from './CameraCapture'
import VoiceRecorder, { canRecord } from './VoiceRecorder'

/** Message input: text, camera (no uploads) and voice notes. */
export default function Composer({ onSend, disabled, canStart, canEnd }) {
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [camera, setCamera] = useState(false)

  const run = async (fn) => {
    setBusy(true)
    setError('')
    try {
      await fn()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const sendText = (e) => {
    e.preventDefault()
    const body = text.trim()
    if (!body) return
    run(async () => {
      await onSend({ kind: 'text', body })
      setText('')
    })
  }

  const sendVoice = (file, duration) => run(() => onSend({ kind: 'voice', file, duration_sec: duration }))

  return (
    <div className="composer">
      {error && <div className="composer-error" role="alert">{error}</div>}
      <form onSubmit={sendText} className="composer-row">
        <button type="button" className="icon-btn" aria-label="Take a photo" disabled={disabled || busy}
          onClick={() => setCamera(true)}>
          <Icon name="camera" />
        </button>
        <input
          className="composer-input" value={text} placeholder="Message" maxLength={4000}
          onChange={(e) => setText(e.target.value)} disabled={disabled} aria-label="Message"
        />
        {text.trim() || !canRecord() ? (
          <button className="send-btn" disabled={disabled || busy || !text.trim()} aria-label="Send message">
            <Icon name="send" />
          </button>
        ) : (
          <VoiceRecorder disabled={disabled || busy} onError={setError} onRecorded={sendVoice} />
        )}
      </form>
      {camera && <CameraCapture canStart={canStart} canEnd={canEnd} onSend={onSend} onClose={() => setCamera(false)} />}
    </div>
  )
}
