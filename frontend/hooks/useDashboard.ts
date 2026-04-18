import { useState, useEffect } from 'react'
import { apiClient } from '@/services/apiClient'
import { useNotification } from './useNotification'

export type DataPlaneSegmentStatus = 'ok' | 'unavailable' | 'degraded'

export interface DataPlaneSegment {
  status: DataPlaneSegmentStatus
  detail?: string | null
}

export interface DashboardDataPlane {
  version?: number
  schema_probe?: string
  overall_signal?: 'high' | 'medium' | 'low'
  tables_present?: Record<string, boolean>
  missing_tables?: string[]
  segments?: Record<string, DataPlaneSegment>
  observability_events?: string[]
}

export interface DashboardKpis {
  active_workflows: number
  ai_tasks_completed: number
  revenue_pipeline: number
  agent_accuracy: number
  hours_saved: number
  talent_metrics?: Record<string, unknown>
  finance_metrics?: Record<string, unknown>
  /** % change, last 30d vs prior 30d (see API docs). */
  delta_active_workflows_pct?: number | null
  delta_ai_tasks_pct?: number | null
  delta_revenue_pipeline_pct?: number | null
  delta_agent_accuracy_pct?: number | null
  delta_hours_saved_pct?: number | null
  /** Schema + query segment health from GET /dashboard/kpis. */
  data_plane?: DashboardDataPlane
}

export interface ActivityItem {
  timestamp: string
  action: string
  resource_type: string
  description: string
  user_name: string
}

function isDashboardKpis(x: unknown): x is DashboardKpis {
  return (
    typeof x === 'object' &&
    x !== null &&
    'active_workflows' in x &&
    'ai_tasks_completed' in x
  )
}

export function useDashboard() {
  const [kpis, setKpis] = useState<DashboardKpis | null>(null)
  const [activity, setActivity] = useState<ActivityItem[]>([])
  const [loading, setLoading] = useState(true)
  const { notify } = useNotification()

  useEffect(() => {
    let mounted = true

    const fetchDashboardData = async () => {
      try {
        setLoading(true)
        const [kpisRaw, activityRaw] = await Promise.all([
          apiClient.getDashboardKpis().catch(() => null),
          apiClient.getActivityFeed(50).catch(() => []),
        ])

        if (mounted) {
          setKpis(isDashboardKpis(kpisRaw) ? kpisRaw : null)
          setActivity(Array.isArray(activityRaw) ? activityRaw : [])
        }
      } catch (error: unknown) {
        console.error('Failed to fetch dashboard data:', error)
        if (mounted) notify('Dashboard Error', 'Failed to load dashboard data', 'error')
      } finally {
        if (mounted) setLoading(false)
      }
    }

    fetchDashboardData()
    return () => {
      mounted = false
    }
  }, [notify])

  return { kpis, activity, loading }
}
