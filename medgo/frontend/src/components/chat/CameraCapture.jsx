import { useEffect, useRef, useState } from 'react'
import Icon from '../Icon'

const MAX_EDGE = 1600

/**
 * Live camera only: there is deliberately no way to choose an existing file, so every photo in the
 * chat was taken on the spot. After the shot, the helper can send it as Start, as End, or plainly.
 */
export default function CameraCapture({ canStart, canEnd, onSend, onClose }) {
  const video = useRef(null)
  const stream = useRef(null)
  const [error, setError] = useState('')
  const [shot, setShot] = useState(null) // { blob, url }
  const [tag, setTag] = useState('') // '' | 'start' | 'end', chosen after the shot, applied on Send
  const [busy, setBusy] = useState(false)

  const stop = () => stream.current?.getTracks().forEach((t) => t.stop())

  const start = async () => {
    setError('')
    if (!navigator.mediaDevices?.getUserMedia) {
      setError('The camera is not available here. Open MedGO over HTTPS (or on localhost) in a browser that allows camera access.')
      return
    }
    try {
      stream.current = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: 'environment' }, width: { ideal: 1920 } }, audio: false,
      })
      if (video.current) video.current.srcObject = stream.current
    } catch {
      setError('Camera access was blocked. Allow the camera for this site in your browser settings, then try again.')
    }
  }

  useEffect(() => {
    start()
    return stop
  }, [])
  useEffect(() => () => shot && URL.revokeObjectURL(shot.url), [shot])

  const capture = () => {
    const v = video.current
    if (!v?.videoWidth) return
    const scale = Math.min(1, MAX_EDGE / Math.max(v.videoWidth, v.videoHeight))
    const canvas = document.createElement('canvas')
    canvas.width = Math.round(v.videoWidth * scale)
    canvas.height = Math.round(v.videoHeight * scale)
    canvas.getContext('2d').drawImage(v, 0, 0, canvas.width, canvas.height)
    canvas.toBlob((blob) => {
      if (!blob) return setError('Could not take the photo. Please try again.')
      stop()
      setShot({ blob, url: URL.createObjectURL(blob) })
    }, 'image/jpeg', 0.85)
  }

  const retake = () => {
    setShot(null)
    setTag('')
    start()
  }

  const send = async () => {
    setBusy(true)
    setError('')
    try {
      const file = new File([shot.blob], `photo-${Date.now()}.jpg`, { type: 'image/jpeg' })
      await onSend({ kind: 'photo', file, ...(tag && { tag }) })
      onClose()
    } catch (e) {
      setError(e.message)
      setBusy(false)
    }
  }

  const close = () => { stop(); onClose() }

  return (
    <div className="camera" role="dialog" aria-modal="true" aria-label="Take a photo">
      <button className="icon-btn camera-close" aria-label="Close camera" onClick={close}><Icon name="x" /></button>

      <div className="camera-stage">
        {shot ? <img src={shot.url} alt="Photo preview" /> : <video ref={video} autoPlay playsInline muted />}
      </div>

      {error && <div className="camera-error" role="alert">{error}</div>}

      {!shot && !error && (
        <div className="camera-bar">
          <button className="shutter" aria-label="Take photo" onClick={capture} />
        </div>
      )}
      {!shot && error && (
        <div className="camera-bar"><button className="btn" onClick={start}>Try again</button></div>
      )}

      {shot && (
        <div className="camera-bar camera-choices">
          {(canStart || canEnd) && (
            <>
              <div className="tag-pick" role="group" aria-label="Mark this photo as">
                <button className={`btn btn-start ${tag === 'start' ? 'on' : ''}`} aria-pressed={tag === 'start'} disabled={busy || !canStart}
                  onClick={() => setTag(tag === 'start' ? '' : 'start')}>Start</button>
                <button className={`btn btn-end ${tag === 'end' ? 'on' : ''}`} aria-pressed={tag === 'end'} disabled={busy || !canEnd}
                  onClick={() => setTag(tag === 'end' ? '' : 'end')}>End</button>
              </div>
              <p className="tag-note">
                {canStart ? 'Start begins the task. End unlocks once it has started.' : 'The task has started. End completes it.'}
              </p>
            </>
          )}
          <div className="camera-final">
            <button className="btn btn-ghost" disabled={busy} onClick={retake}>Retake</button>
            <button className="btn btn-primary" disabled={busy} onClick={send}>
              {busy ? 'Sending…' : tag ? `Send as ${tag === 'start' ? 'Start' : 'End'}` : 'Send'}
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
