import { useEffect, useRef, useState, type ReactNode } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { useToast } from '@/components/ui/use-toast'
import { useAuth } from '@/context/auth-context'
import { NotificationSocketContext } from '@/context/notification-socket-context'
import { apiClient, getStoredToken } from '@/services/api'

function buildWsUrl(token: string): string {
  const base = apiClient.defaults.baseURL || 'http://127.0.0.1:8000/api/v1'
  try {
    const url = new URL(base, window.location.origin)
    const wsProto = url.protocol === 'https:' ? 'wss:' : 'ws:'
    const cleanPath = url.pathname.replace(/\/+$/, '')
    return `${wsProto}//${url.host}${cleanPath}/notifications/ws?token=${encodeURIComponent(token)}`
  } catch {
    const wsProto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    return `${wsProto}//127.0.0.1:8000/api/v1/notifications/ws?token=${encodeURIComponent(token)}`
  }
}

export function NotificationSocketProvider({ children }: { children: ReactNode }) {
  const { isAuthenticated, authData } = useAuth()
  const queryClient = useQueryClient()
  const { showToast } = useToast()
  const [socketOpen, setSocketOpen] = useState(false)
  const retryRef = useRef(0)
  const userId = authData?.user.id

  useEffect(() => {
    if (!isAuthenticated || !userId) {
      return
    }
    const token = getStoredToken()
    if (!token) return

    let closedByEffect = false
    let ws: WebSocket | null = null
    let reconnectTimer: number | null = null
    let pingTimer: number | null = null

    const connect = () => {
      if (closedByEffect) return
      const currentToken = getStoredToken()
      if (!currentToken) return

      ws = new WebSocket(buildWsUrl(currentToken))

      ws.onopen = () => {
        retryRef.current = 0
        setSocketOpen(true)
        queryClient.invalidateQueries({ queryKey: ['notifications-unread-count'] })
        queryClient.invalidateQueries({ queryKey: ['notifications-feed'] })
        queryClient.invalidateQueries({ queryKey: ['notifications-list'] })

        pingTimer = window.setInterval(() => {
          if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send('ping')
          }
        }, 25_000)
      }

      ws.onmessage = (ev) => {
        try {
          const data = JSON.parse(ev.data)
          if (data?.event === 'notification.created' && data.notification) {
            queryClient.invalidateQueries({ queryKey: ['notifications-unread-count'] })
            queryClient.invalidateQueries({ queryKey: ['notifications-feed'] })
            queryClient.invalidateQueries({ queryKey: ['notifications-list'] })
            showToast({
              title: data.notification.title || 'New Notification',
              description: data.notification.message || '',
              variant: 'info',
            })
          }
        } catch {
          // Ignore non-JSON frames
        }
      }

      ws.onclose = () => {
        setSocketOpen(false)
        if (pingTimer !== null) {
          window.clearInterval(pingTimer)
          pingTimer = null
        }
        if (!closedByEffect) {
          const delay = Math.min(30_000, 1500 * 2 ** retryRef.current)
          retryRef.current += 1
          reconnectTimer = window.setTimeout(connect, delay)
        }
      }

      ws.onerror = () => {
        ws?.close()
      }
    }

    connect()

    return () => {
      closedByEffect = true
      setSocketOpen(false)
      if (pingTimer !== null) window.clearInterval(pingTimer)
      if (reconnectTimer !== null) window.clearTimeout(reconnectTimer)
      ws?.close()
    }
  }, [isAuthenticated, userId, queryClient, showToast])

  const isConnected = Boolean(isAuthenticated && userId && socketOpen)

  return (
    <NotificationSocketContext.Provider value={{ isConnected }}>
      {children}
    </NotificationSocketContext.Provider>
  )
}
