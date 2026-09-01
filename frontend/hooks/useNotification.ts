import { useCallback } from 'react'
import { useUIStore } from '@/store'

function isNonCriticalError(title: string, message: string) {
  const s = `${title} ${message}`.toLowerCase()
  return (
    s.includes('404') ||
    s.includes('not found') ||
    s.includes('empty') ||
    s.includes('could not load agent console data') ||
    s.includes('failed to load dashboard data')
  )
}

export function useNotification() {
  const addNotification = useUIStore((state) => state.addNotification)
  const removeNotification = useUIStore((state) => state.removeNotification)

  const notify = useCallback(
    (
      title: string,
      message: string,
      type: 'success' | 'error' | 'info' | 'warning' = 'info',
      timeout: number = 3000
    ) => {
      if (type === 'error' && isNonCriticalError(title, message)) {
        return
      }
      const id = Math.random().toString(36).substring(2, 9)
      
      addNotification({
        id,
        title,
        message,
        type,
        timestamp: Date.now(),
      })

      if (timeout > 0) {
        setTimeout(() => {
          removeNotification(id)
        }, timeout)
      }
    },
    [addNotification, removeNotification]
  )

  return { notify }
}
