import { useEffect, useRef } from 'react'
import { freshAccessToken, wsUrl } from '../api/client'

/**
 * Keeps a WebSocket open to `path` and calls onEvent(event, data) for each server push.
 * Reconnects with backoff; fetches a fresh token each time. Close codes 4401/4403 are final.
 */
export function useSocket(path, onEvent, { enabled = true, onOpen } = {}) {
  const handler = useRef(onEvent)
  const opened = useRef(onOpen)
  handler.current = onEvent
  opened.current = onOpen

  useEffect(() => {
    if (!enabled || !path) return undefined
    let socket
    let timer
    let attempt = 0
    let stopped = false

    const connect = async () => {
      const token = await freshAccessToken()
      if (stopped || !token) return
      socket = new WebSocket(wsUrl(path, token))
      socket.onopen = () => {
        const reconnected = attempt > 0
        attempt = 0
        opened.current?.(reconnected)
      }
      socket.onmessage = (e) => {
        try {
          const { event, data } = JSON.parse(e.data)
          handler.current?.(event, data)
        } catch {
          /* ignore malformed frames */
        }
      }
      socket.onclose = (e) => {
        if (stopped || e.code === 4401 || e.code === 4403) return
        timer = setTimeout(connect, Math.min(15000, 1000 * 2 ** attempt++))
      }
    }
    connect()

    return () => {
      stopped = true
      clearTimeout(timer)
      socket?.close()
    }
  }, [path, enabled])
}
