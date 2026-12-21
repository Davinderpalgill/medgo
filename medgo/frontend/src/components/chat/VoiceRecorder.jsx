import { useEffect, useRef, useState } from 'react'
import { fmtClock } from '../../utils'
import Icon from '../Icon'

const MAX_SECONDS = 120
// Chrome/Firefox give webm/ogg; Safari only mp4. Pick the first the browser can record.
const MIME_CANDIDATES = ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/mp4']

export const canRecord = () =>
  typeof MediaRecorder !== 'undefined' && Boolean(navigator.mediaDevices?.getUserMedia)

/**
 * Inline recorder. Shows a timer with cancel/send controls while recording and calls
 * onRecorded(file, durationSeconds) when sent. Needs HTTPS or localhost for mic access.
 */
export default function VoiceRecorder({ onRecorded, onError, disabled }) {
  const [recording, setRecording] = useState(false)
  const [seconds, setSeconds] = useState(0)
  const recorder = useRef(null)
  const stream = useRef(null)
  const chunks = useRef([])
  const timer = useRef(null)
  const cancelled = useRef(false)
  const elapsed = useRef(0)

  const cleanup = () => {
    clearInterval(timer.current)
    stream.current?.getTracks().forEach((t) => t.stop())
    stream.current = null
    setRecording(false)
  }
  useEffect(() => cleanup, [])

  const start = async () => {
    try {
      stream.current = await navigator.mediaDevices.getUserMedia({ audio: true })
    } catch {
      onError?.('Microphone access was blocked. Allow it in the browser settings to send voice notes.')
      return
    }
    const mimeType = MIME_CANDIDATES.find((m) => MediaRecorder.isTypeSupported(m))
    const rec = new MediaRecorder(stream.current, mimeType ? { mimeType } : undefined)
    chunks.current = []
    cancelled.current = false
    elapsed.current = 0
    rec.ondataavailable = (e) => e.data.size && chunks.current.push(e.data)
    rec.onstop = () => {
      const duration = elapsed.current
      const type = (rec.mimeType || mimeType || 'audio/webm').split(';')[0]
      cleanup()
      if (cancelled.current || !chunks.current.length) return
      const ext = type.includes('mp4') ? 'm4a' : type.includes('ogg') ? 'ogg' : 'webm'
      onRecorded(new File(chunks.current, `voice-${Date.now()}.${ext}`, { type }), duration)
    }
    rec.start()
    recorder.current = rec
    setSeconds(0)
    setRecording(true)
    timer.current = setInterval(() => {
      elapsed.current += 1
      setSeconds(elapsed.current)
      if (elapsed.current >= MAX_SECONDS) rec.stop()
    }, 1000)
  }

  const stop = (cancel) => {
    cancelled.current = cancel
    recorder.current?.state === 'recording' ? recorder.current.stop() : cleanup()
  }

  if (!recording) {
    return (
      <button type="button" className="icon-btn" onClick={start} disabled={disabled} aria-label="Record voice note">
        <Icon name="mic" />
      </button>
    )
  }
  return (
    <div className="recording" role="status">
      <span className="rec-dot" />
      <span className="rec-time">{fmtClock(seconds)}</span>
      <button type="button" className="icon-btn" onClick={() => stop(true)} aria-label="Cancel recording">
        <Icon name="x" />
      </button>
      <button type="button" className="send-btn" onClick={() => stop(false)} aria-label="Send voice note">
        <Icon name="send" />
      </button>
    </div>
  )
}
