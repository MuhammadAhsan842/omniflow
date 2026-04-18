import { useCallback } from 'react'
import { useUIStore } from '@/store'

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
