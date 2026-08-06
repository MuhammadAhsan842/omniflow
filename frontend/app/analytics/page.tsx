/**
 * Analytics — standalone BI route.
 *
 * The dashboard body lives in components/analytics/AnalyticsDashboard so it
 * can also be embedded as a tab inside FinanceFlow / GrowthFlow.
 */
import { AnalyticsDashboard } from '@/components/analytics/AnalyticsDashboard'

export default function AnalyticsPage() {
  return (
    <div className="light min-h-screen bg-surface-0 text-fg-primary">
      <AnalyticsDashboard backHref="/dashboard" />
    </div>
  )
}
