import { useEffect } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { useAuthStore } from '../store/authStore'

export function useProjectSocket(projectId: string | undefined) {
  const token = useAuthStore((s) => s.accessToken)
  const queryClient = useQueryClient()

  useEffect(() => {
    if (!projectId || !token) return

    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const wsBase = import.meta.env.VITE_WS_BASE_URL || `${protocol}//${window.location.host}/api/v1`
    const ws = new WebSocket(`${wsBase}/ws/projects/${projectId}?token=${encodeURIComponent(token)}`)

    let pingTimer: number | undefined

    ws.onopen = () => {
      pingTimer = window.setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) {
          ws.send('ping')
        }
      }, 25000)
    }

    ws.onmessage = (event) => {
      if (event.data === 'pong') return
      try {
        const msg = JSON.parse(event.data)
        if (msg.event) {
          queryClient.invalidateQueries({ queryKey: ['tasks', projectId] })
          queryClient.invalidateQueries({ queryKey: ['project', projectId] })
          if (msg.task_id) {
            queryClient.invalidateQueries({ queryKey: ['comments', msg.task_id] })
          }
        }
      } catch {
        // Ignore malformed messages
      }
    }

    return () => {
      if (pingTimer) window.clearInterval(pingTimer)
      ws.close()
    }
  }, [projectId, token, queryClient])
}
