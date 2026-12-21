import { useEffect, useRef, useState } from 'react'
import { fmtClock } from '../../utils'
import Icon from '../Icon'

/**
 * Voice-note player. MediaRecorder files often lack duration metadata, so the duration
 * recorded at upload time (`duration`) is the source of truth for display.
 */
export default function AudioPlayer({ src, duration = 0 }) {
  const audio = useRef(null)
  const [playing, setPlaying] = useState(false)
  const [elapsed, setElapsed] = useState(0)

  useEffect(() => {
    const el = audio.current
    const tick = () => setElapsed(el.currentTime)
    const end = () => { setPlaying(false); setElapsed(0) }
    el.addEventListener('timeupdate', tick)
    el.addEventListener('ended', end)
    el.addEventListener('pause', () => setPlaying(false))
    el.addEventListener('play', () => setPlaying(true))
    return () => {
      el.removeEventListener('timeupdate', tick)
      el.removeEventListener('ended', end)
    }
  }, [])

  const toggle = () => {
    const el = audio.current
    if (el.paused) {
      document.querySelectorAll('audio').forEach((a) => a !== el && a.pause()) // one at a time
      el.play().catch(() => setPlaying(false))
    } else el.pause()
  }

  const seek = (e) => {
    const el = audio.current
    if (duration) el.currentTime = (Number(e.target.value) / 100) * duration
  }

  const pct = duration ? Math.min(100, (elapsed / duration) * 100) : 0
  return (
    <div className="audio">
      <button className="audio-btn" onClick={toggle} aria-label={playing ? 'Pause voice note' : 'Play voice note'}>
        <Icon name={playing ? 'pause' : 'play'} size={18} />
      </button>
      <input
        type="range" min="0" max="100" step="1" value={pct} onChange={seek}
        aria-label="Seek" className="audio-seek" style={{ '--pct': `${pct}%` }}
      />
      <span className="audio-time">{fmtClock(Math.round(playing || elapsed ? elapsed : duration))}</span>
      <audio ref={audio} src={src} preload="metadata" />
    </div>
  )
}
