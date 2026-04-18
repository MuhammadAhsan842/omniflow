import { useState, useEffect, useCallback } from 'react'
import { apiClient } from '@/services/apiClient'
import { useNotification } from './useNotification'

export type PendingInterruptItem = {
  id: string
  thread_id?: string | null
  correlation_id?: string | null
  goal?: string
  interrupt_step_id?: string | null
  created_at?: string | null
}

export function useAgentsConsole() {
  const [capabilities, setCapabilities] = useState<Record<string, unknown> | null>(null)
  const [agentStatus, setAgentStatus] = useState<Record<string, unknown> | null>(null)
  const [roadmap, setRoadmap] = useState<Record<string, unknown> | null>(null)
  const [audit, setAudit] = useState<unknown[]>([])
  const [pendingInterrupts, setPendingInterrupts] = useState<PendingInterruptItem[]>([])
  const [loading, setLoading] = useState(true)
  const [running, setRunning] = useState(false)
  const { notify } = useNotification()

  const refresh = useCallback(async () => {
    setLoading(true)
    try {
      const [cap, aud, st, rm, intr] = await Promise.all([
        apiClient.getCrmCapabilities().catch(() => null),
        apiClient.getAgentAudit(30).catch(() => ({ entries: [] })),
        apiClient.getAgentsStatus().catch(() => null),
        apiClient.getAgentsRoadmap().catch(() => null),
        apiClient.getAgentsInterruptsPending(50).catch(() => ({ items: [] })),
      ])
      setCapabilities(cap && typeof cap === 'object' ? (cap as Record<string, unknown>) : null)
      setAgentStatus(st && typeof st === 'object' ? (st as Record<string, unknown>) : null)
      setRoadmap(rm && typeof rm === 'object' ? (rm as Record<string, unknown>) : null)
      const items =
        intr && typeof intr === 'object' && intr !== null && 'items' in intr
          ? (intr as { items: unknown }).items
          : []
      setPendingInterrupts(Array.isArray(items) ? (items as PendingInterruptItem[]) : [])
      const entries = aud && typeof aud === 'object' && aud !== null && 'entries' in aud
        ? (aud as { entries: unknown[] }).entries
        : []
      setAudit(Array.isArray(entries) ? entries : [])
    } catch (e) {
      console.error(e)
      notify('Agents', 'Could not load agent console data', 'error')
    } finally {
      setLoading(false)
    }
  }, [notify])

  useEffect(() => {
    refresh()
  }, [refresh])

  const runGoal = async (goal: string, threadId?: string) => {
    if (!goal.trim()) return null
    setRunning(true)
    try {
      const result = await apiClient.omniflowRun(goal.trim(), threadId)
      notify('OmniFlow', 'Run completed', 'info')
      await refresh()
      return result
    } catch (e: unknown) {
      const msg = e && typeof e === 'object' && 'message' in e ? String((e as Error).message) : 'Run failed'
      notify('OmniFlow', msg, 'error')
      throw e
    } finally {
      setRunning(false)
    }
  }

  return {
    capabilities,
    agentStatus,
    roadmap,
    audit,
    pendingInterrupts,
    loading,
    running,
    refresh,
    runGoal,
  }
}
