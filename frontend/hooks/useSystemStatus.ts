import { useState, useEffect, useCallback } from 'react'
import { apiClient } from '@/services/apiClient'

/** Fast snapshot from GET /api/v1/system/status (no DB/Redis by default). */
export function useSystemStatus(deep = false) {
  const [data, setData] = useState<Record<string, unknown> | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const d = await apiClient.getSystemStatus(deep)
      setData(d && typeof d === 'object' ? (d as Record<string, unknown>) : null)
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to load system status')
      setData(null)
    } finally {
      setLoading(false)
    }
  }, [deep])

  useEffect(() => {
    refresh()
  }, [refresh])

  return { data, loading, error, refresh }
}
