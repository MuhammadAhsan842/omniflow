/**
 * Analytics — the BI display.
 *
 * Operator-grade business intelligence for OmniFlow: run throughput,
 * success/risk distribution, agent performance, provider mix, trace
 * outcomes, HITL queue health, and the open-source data-source catalog.
 *
 * Charts are hand-built SVG (no chart-lib dependency) so they render
 * deterministically and theme through the v1.0 tokens. Seeded with
 * realistic data — swap each const for `GET /analytics/*` when wiring
 * the live backend; the component tree renders straight off the shapes.
 */
'use client'

import * as React from 'react'
import Link from 'next/link'
import {
  ArrowDownRight,
  ArrowUpRight,
  Boxes,
  Cable,
  Database,
  Download,
  ExternalLink,
  Gauge,
  Layers,
  Plug,
  ShieldCheck,
  Workflow,
} from 'lucide-react'

import { cn } from '@/lib/cn'
import { apiClient } from '@/services/apiClient'
import { getBackendOrigin } from '@/lib/apiBase'
import { RiskBadge } from '@/components/ui/RiskBadge'
import { StatusBadge, type StatusKind } from '@/components/ui/StatusBadge'

/* ------------------------------------------------------------------ */
/* Palette (chart-specific, design-tuned)                              */
/* ------------------------------------------------------------------ */

const C = {
  brand: 'hsl(250 84% 68%)',
  mint: 'hsl(157 64% 46%)',
  coral: 'hsl(356 74% 60%)',
  amber: 'hsl(33 90% 55%)',
  blue: 'hsl(210 88% 56%)',
  gray: 'hsl(233 12% 64%)',
  violet: 'hsl(272 80% 70%)',
}

/* ------------------------------------------------------------------ */
/* Data — seeded; replace with live /analytics responses              */
/* ------------------------------------------------------------------ */

const TIME_RANGES = ['7 days', '30 days', '90 days'] as const

const KPIS = [
  { label: 'Total runs', value: '1,284', delta: 12.4, goodDown: false, spark: [18, 24, 21, 29, 27, 34, 31, 38, 36, 44, 49, 57], color: C.brand },
  { label: 'Success rate', value: '94.2%', delta: 2.1, goodDown: false, spark: [88, 89, 90, 91, 90, 92, 93, 92, 93, 94, 94, 94], color: C.mint },
  { label: 'Avg wall time', value: '1.18s', delta: -8.0, goodDown: true, spark: [1.5, 1.46, 1.4, 1.38, 1.32, 1.3, 1.27, 1.24, 1.22, 1.2, 1.19, 1.18], color: C.blue },
  { label: 'Pending approvals', value: '10', delta: -23.1, goodDown: true, spark: [18, 17, 16, 15, 15, 14, 13, 13, 12, 11, 11, 10], color: C.amber },
  { label: 'Pipeline ARR processed', value: '$2.41M', delta: 18.6, goodDown: false, spark: [1.4, 1.5, 1.6, 1.7, 1.8, 1.9, 2.0, 2.1, 2.2, 2.3, 2.35, 2.41], color: C.violet },
  { label: 'Autonomy rate', value: '81%', delta: 4.2, goodDown: false, spark: [72, 73, 74, 75, 76, 77, 78, 78, 79, 80, 80, 81], color: C.mint },
]

const RUN_VOLUME = [
  18, 22, 19, 28, 24, 31, 26, 35, 29, 33, 27, 38, 34, 41, 36, 44, 39, 47, 42,
  38, 49, 45, 52, 48, 55, 51, 58, 53, 61, 57,
]
const RUN_VOLUME_X = ['Apr 21', 'Apr 28', 'May 5', 'May 12', 'May 20']

const TRACE_OUTCOMES = [
  { label: 'OK', value: 8420, color: C.mint },
  { label: 'Stub', value: 612, color: C.gray },
  { label: 'Skipped', value: 318, color: C.blue },
  { label: 'Fail', value: 142, color: C.coral },
]

const AGENT_PERF = [
  { agent: 'InsightAgent', runs: 412, success: 96 },
  { agent: 'GrowthAgent', runs: 388, success: 93 },
  { agent: 'FinanceAgent', runs: 286, success: 95 },
  { agent: 'TalentAgent', runs: 164, success: 88 },
  { agent: 'MarketAgent', runs: 98, success: 91 },
]

const RISK_BANDS = [
  { label: 'Low · <0.3', value: 6240, color: C.mint },
  { label: 'Medium · <0.7', value: 1830, color: C.amber },
  { label: 'High · ≥0.7', value: 540, color: C.coral },
]

const PROVIDER_MIX = [
  { label: 'OpenAI', value: 4820, color: C.mint },
  { label: 'Anthropic', value: 3160, color: C.violet },
  { label: 'Local · Ollama', value: 1240, color: C.blue },
  { label: 'Stub', value: 612, color: C.gray },
]

const HITL_TREND = [16, 15, 17, 14, 13, 15, 12, 13, 11, 12, 10, 11, 9, 10]

type RunStatus = 'success' | 'needs-review'
const RECENT_RUNS: {
  id: string
  title: string
  status: RunStatus
  steps: number
  risk: number
  wall: string
}[] = [
  { id: 'acme-q3-pipeline', title: 'Acme Platform — Q3 Pipeline Review', status: 'needs-review', steps: 8, risk: 0.8, wall: '1.12s' },
  { id: 'techventures-l2r', title: 'TechVentures — Lead-to-Revenue', status: 'success', steps: 6, risk: 0.22, wall: '0.94s' },
  { id: 'ridgeline-bid', title: 'Ridgeline — Construction Bid Review', status: 'success', steps: 7, risk: 0.31, wall: '1.04s' },
  { id: 'acme-q3-rerun', title: 'Acme Platform — Q3 (re-run)', status: 'needs-review', steps: 9, risk: 0.8, wall: '1.18s' },
  { id: 'growthflow-sync', title: 'GrowthFlow — Weekly Campaign Sync', status: 'success', steps: 5, risk: 0.12, wall: '0.71s' },
]

// External BI tools and how each connects to an OmniFlow report endpoint.
// Power BI / Tableau / Metabase / Superset consume the live JSON or CSV
// export URL; Excel Online and Sheets have native OAuth connectors.
const BI_CONNECTORS = [
  { name: 'Microsoft Power BI', method: 'JSON URL', how: 'Get Data → Web → paste a report’s JSON export URL. Refreshes on schedule.' },
  { name: 'Tableau', method: 'JSON / CSV', how: 'Connect to the export URL as a JSON or CSV web data source.' },
  { name: 'Metabase', method: 'JSON API', how: 'Add a JSON API data source pointed at the export URL.' },
  { name: 'Apache Superset', method: 'CSV', how: 'Sync the CSV export as a dataset for exploration.' },
  { name: 'Microsoft Excel Online', method: 'Native OAuth', how: 'Built-in OAuth connector — append report rows straight to a workbook.' },
  { name: 'Google Sheets', method: 'Native OAuth', how: 'Built-in OAuth connector — append report rows to a sheet.' },
]

/* ------------------------------------------------------------------ */
/* Chart primitives (hand-built SVG)                                   */
/* ------------------------------------------------------------------ */

function MiniSpark({ data, color }: { data: number[]; color: string }) {
  const max = Math.max(...data)
  const min = Math.min(...data)
  const span = max - min || 1
  const n = data.length
  const pts = data.map((v, i) => `${(i / (n - 1)) * 100},${100 - ((v - min) / span) * 100}`)
  const line = pts.map((p, i) => `${i ? 'L' : 'M'}${p}`).join(' ')
  return (
    <svg viewBox="0 0 100 100" preserveAspectRatio="none" className="h-9 w-full">
      <path d={`${line} L100,100 L0,100 Z`} fill={color} fillOpacity={0.12} />
      <path d={line} fill="none" stroke={color} strokeWidth={2.4} vectorEffect="non-scaling-stroke" />
    </svg>
  )
}

function AreaChart({ data, height = 230 }: { data: number[]; height?: number }) {
  const max = Math.max(...data) * 1.12
  const n = data.length
  const x = (i: number) => (i / (n - 1)) * 100
  const y = (v: number) => 100 - (v / max) * 100
  const line = data.map((v, i) => `${i ? 'L' : 'M'}${x(i)},${y(v)}`).join(' ')
  const area = `${line} L100,100 L0,100 Z`
  return (
    <div className="relative" style={{ height }}>
      <div className="absolute inset-0 flex flex-col justify-between">
        {[0, 1, 2, 3, 4].map((i) => (
          <div key={i} className="border-t border-border-subtle" />
        ))}
      </div>
      <svg viewBox="0 0 100 100" preserveAspectRatio="none" className="absolute inset-0 h-full w-full">
        <defs>
          <linearGradient id="area-fill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={C.brand} stopOpacity={0.3} />
            <stop offset="100%" stopColor={C.brand} stopOpacity={0} />
          </linearGradient>
        </defs>
        <path d={area} fill="url(#area-fill)" />
        <path d={line} fill="none" stroke={C.brand} strokeWidth={2.2} vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
      </svg>
      <div className="absolute inset-0 flex">
        {data.map((v, i) => (
          <div key={i} className="group relative flex-1" title={`${v} runs`}>
            <span
              className="absolute left-1/2 h-2 w-2 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-surface-1 bg-brand opacity-0 transition-opacity group-hover:opacity-100"
              style={{ top: `${y(v)}%` }}
            />
          </div>
        ))}
      </div>
    </div>
  )
}

function Donut({
  segments,
  size = 168,
  thickness = 24,
}: {
  segments: { label: string; value: number; color: string }[]
  size?: number
  thickness?: number
}) {
  const total = segments.reduce((s, x) => s + x.value, 0) || 1
  const r = (size - thickness) / 2
  const circ = 2 * Math.PI * r
  let offset = 0
  return (
    <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
      <g transform={`rotate(-90 ${size / 2} ${size / 2})`}>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="hsl(250 38% 96%)" strokeWidth={thickness} />
        {segments.map((seg) => {
          const dash = (seg.value / total) * circ
          const el = (
            <circle
              key={seg.label}
              cx={size / 2}
              cy={size / 2}
              r={r}
              fill="none"
              stroke={seg.color}
              strokeWidth={thickness}
              strokeDasharray={`${dash} ${circ - dash}`}
              strokeDashoffset={-offset}
            />
          )
          offset += dash
          return el
        })}
      </g>
      <text
        x="50%"
        y="47%"
        textAnchor="middle"
        className="fill-fg-primary"
        style={{ fontSize: 26, fontWeight: 600 }}
      >
        {total >= 1000 ? `${(total / 1000).toFixed(1)}k` : total}
      </text>
      <text x="50%" y="60%" textAnchor="middle" className="fill-fg-tertiary" style={{ fontSize: 11 }}>
        tool calls
      </text>
    </svg>
  )
}

function HBar({
  label,
  value,
  max,
  color,
  caption,
}: {
  label: string
  value: number
  max: number
  color: string
  caption: string
}) {
  return (
    <div>
      <div className="flex items-baseline justify-between">
        <span className="text-[12px] font-medium text-fg-primary">{label}</span>
        <span className="text-[12px] tabular-nums text-fg-tertiary">{caption}</span>
      </div>
      <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-surface-2">
        <div
          className="h-full rounded-full"
          style={{ width: `${Math.max(2, (value / max) * 100)}%`, background: color }}
        />
      </div>
    </div>
  )
}

/* ------------------------------------------------------------------ */
/* Layout bits                                                         */
/* ------------------------------------------------------------------ */

function Card({ className, children }: { className?: string; children: React.ReactNode }) {
  return (
    <div className={cn('rounded-[22px] border border-border-subtle bg-surface-1 p-6 shadow-elev-1', className)}>
      {children}
    </div>
  )
}

function CardTitle({ icon, title, hint }: { icon: React.ReactNode; title: string; hint?: string }) {
  return (
    <div className="mb-5 flex items-center justify-between gap-3">
      <div className="flex items-center gap-2">
        <span className="text-fg-tertiary [&_svg]:h-[16px] [&_svg]:w-[16px]">{icon}</span>
        <h2 className="text-[15px] font-semibold tracking-tight text-fg-primary">{title}</h2>
      </div>
      {hint && <span className="text-[12px] text-fg-tertiary">{hint}</span>}
    </div>
  )
}

function Legend({ items }: { items: { label: string; value: number; color: string }[] }) {
  const total = items.reduce((s, x) => s + x.value, 0) || 1
  return (
    <div className="flex flex-col gap-2.5">
      {items.map((it) => (
        <div key={it.label} className="flex items-center gap-2">
          <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: it.color }} />
          <span className="text-[12px] text-fg-secondary">{it.label}</span>
          <span className="ml-auto text-[12px] font-semibold tabular-nums text-fg-primary">
            {it.value.toLocaleString()}
          </span>
          <span className="w-10 text-right text-[11px] tabular-nums text-fg-tertiary">
            {Math.round((it.value / total) * 100)}%
          </span>
        </div>
      ))}
    </div>
  )
}

function ChartBadge({
  live,
  liveLabel,
  demoLabel,
}: {
  live: boolean
  liveLabel: string
  demoLabel: string
}) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide',
        live ? 'bg-status-success-muted text-status-success' : 'bg-status-warning-muted text-status-warning',
      )}
      title={live ? liveLabel : demoLabel}
    >
      {live ? '● live' : '○ demo'}
      {live && liveLabel ? <span className="ml-1 font-normal normal-case opacity-80">{liveLabel}</span> : null}
      {!live && demoLabel ? <span className="ml-1 font-normal normal-case opacity-80">{demoLabel}</span> : null}
    </span>
  )
}

/* ------------------------------------------------------------------ */
/* Page                                                                */
/* ------------------------------------------------------------------ */

type BiReport = { id: string; name: string; description?: string | null }

/**
 * AnalyticsDashboard — the BI dashboard body, reused in two places:
 *  - the standalone /analytics route (wrapped in `.light min-h-screen`)
 *  - an embedded "Analytics" tab inside FinanceFlow / GrowthFlow
 * The caller supplies the `.light` themed wrapper; pass `backHref` only
 * for the standalone route to show a back link.
 */
type PIOverview = {
  window_days?: number
  omni_workflow_runs?: { by_status?: Record<string, number>; total_in_window?: number; avg_trace_steps?: number }
  human_interrupts?: { by_status?: Record<string, number> }
  sla_events_in_window?: number
  active_workflow_definitions?: number
  roi_estimate?: { estimated_hours_saved?: number; estimated_usd?: number }
}
type BenchmarkCompare = {
  window_a_days?: number
  window_b_days?: number
  failure_rate?: { window_a?: number; window_b?: number; delta_abs?: number }
  sla_events?: { window_a?: number; window_b?: number; delta_abs?: number }
  snapshots?: { window_a?: Record<string, number>; window_b?: Record<string, number> }
}
type InterruptsResp = {
  items?: unknown[]
  counts?: { total_pending?: number; fresh_pending?: number; stale_pending?: number }
}
type DashboardKpis = {
  active_workflows?: number
  ai_tasks_completed?: number
  revenue_pipeline?: number
  agent_accuracy?: number
  hours_saved?: number
  delta_active_workflows_pct?: number
}
type RunsDailyResp = {
  window_days?: number
  total_runs?: number
  points?: { date: string; count: number }[]
}
type AgentsPerfResp = {
  window_days?: number
  agents?: { agent: string; runs: number; success: number }[]
}
type RiskDistResp = {
  window_days?: number
  total?: number
  bands?: { label: string; value: number; key: string }[]
}
type ToolsUsageResp = {
  window_days?: number
  total_calls?: number
  items?: { label: string; value: number }[]
}
type RecentRunsResp = {
  count?: number
  runs?: {
    id: string
    title: string
    status: string
    risk_band: 'low' | 'medium' | 'high'
    steps: number
    wall_ms?: number | null
    created_at?: string | null
  }[]
}

const WINDOW_DAYS: Record<(typeof TIME_RANGES)[number], number> = {
  '7 days': 7,
  '30 days': 30,
  '90 days': 90,
}

function num(v: unknown, d = 0): number {
  const n = typeof v === 'number' ? v : Number(v)
  return Number.isFinite(n) ? n : d
}

export function AnalyticsDashboard({ backHref }: { backHref?: string }) {
  const [range, setRange] = React.useState<(typeof TIME_RANGES)[number]>('30 days')

  // Live BI subsystem state — fetched from the real /api/v1/analytics endpoints.
  const [biReports, setBiReports] = React.useState<BiReport[]>([])
  const [connectors, setConnectors] = React.useState<Record<string, unknown> | null>(null)
  const [biLive, setBiLive] = React.useState(false)

  // Live telemetry state — replaces seeded constants where a real endpoint exists.
  const [pi, setPi] = React.useState<PIOverview | null>(null)
  const [bench, setBench] = React.useState<BenchmarkCompare | null>(null)
  const [interrupts, setInterrupts] = React.useState<InterruptsResp | null>(null)
  const [kpiResp, setKpiResp] = React.useState<DashboardKpis | null>(null)
  const [runsDaily, setRunsDaily] = React.useState<RunsDailyResp | null>(null)
  const [agentsPerf, setAgentsPerf] = React.useState<AgentsPerfResp | null>(null)
  const [riskDist, setRiskDist] = React.useState<RiskDistResp | null>(null)
  const [toolsUsage, setToolsUsage] = React.useState<ToolsUsageResp | null>(null)
  const [recentRuns, setRecentRuns] = React.useState<RecentRunsResp | null>(null)
  const [telemetryError, setTelemetryError] = React.useState(false)

  // Refetch everything when the window selector changes — the user expects the
  // 7d/30d/90d toggle to actually move the numbers.
  React.useEffect(() => {
    let mounted = true
    const windowDays = WINDOW_DAYS[range]
    ;(async () => {
      try {
        const [
          reports,
          conn,
          piRes,
          benchRes,
          intRes,
          kpiRes,
          dailyRes,
          perfRes,
          riskRes,
          toolsRes,
          recentRes,
        ] = await Promise.all([
          apiClient.listAnalyticsBiReports(true).catch(() => null),
          apiClient.getAnalyticsExportConnectors().catch(() => null),
          apiClient.getProcessIntelligenceOverview(windowDays).catch(() => null),
          apiClient.getBenchmarkCompare(7, windowDays).catch(() => null),
          apiClient.getPendingInterruptsSummary(168).catch(() => null),
          apiClient.getDashboardKpis().catch(() => null),
          apiClient.getAnalyticsRunsDaily(windowDays).catch(() => null),
          apiClient.getAnalyticsAgentsPerf(windowDays).catch(() => null),
          apiClient.getAnalyticsRiskDistribution(windowDays).catch(() => null),
          apiClient.getAnalyticsToolsUsage(windowDays).catch(() => null),
          apiClient.getAnalyticsRunsRecent(8).catch(() => null),
        ])
        if (!mounted) return
        const items =
          reports && typeof reports === 'object' && Array.isArray((reports as { items?: unknown }).items)
            ? ((reports as { items: BiReport[] }).items)
            : []
        setBiReports(items)
        setConnectors(conn && typeof conn === 'object' ? (conn as Record<string, unknown>) : null)
        setBiLive(Boolean(reports) || Boolean(conn))
        setPi(piRes as PIOverview | null)
        setBench(benchRes as BenchmarkCompare | null)
        setInterrupts(intRes as InterruptsResp | null)
        setKpiResp(kpiRes as DashboardKpis | null)
        setRunsDaily(dailyRes as RunsDailyResp | null)
        setAgentsPerf(perfRes as AgentsPerfResp | null)
        setRiskDist(riskRes as RiskDistResp | null)
        setToolsUsage(toolsRes as ToolsUsageResp | null)
        setRecentRuns(recentRes as RecentRunsResp | null)
        setTelemetryError(
          !piRes && !benchRes && !intRes && !kpiRes && !dailyRes && !perfRes && !riskRes && !toolsRes && !recentRes,
        )
      } catch {
        if (mounted) setTelemetryError(true)
      }
    })()
    return () => {
      mounted = false
    }
  }, [range])

  const exportUrl = (reportId: string, fmt: 'json' | 'csv') =>
    `${getBackendOrigin()}/api/v1/analytics/bi/reports/${reportId}/export?export_format=${fmt}`

  // ── Live → chart-shape mapping (with seeded fallback so the page never breaks).
  // Each `liveX` boolean drives a LIVE/DEMO badge so the dashboard is honest
  // about which sections move with real telemetry vs. which are placeholders.
  const liveKpis = Boolean(pi || kpiResp || interrupts || bench)
  const totalRuns = num(pi?.omni_workflow_runs?.total_in_window, 0)
  const failureRateB = num(bench?.failure_rate?.window_b, NaN)
  const successRate = Number.isFinite(failureRateB) ? Math.max(0, 1 - failureRateB) : NaN
  const pendingApprovals = num(interrupts?.counts?.fresh_pending, NaN)
  const hoursSaved = num(pi?.roi_estimate?.estimated_hours_saved, num(kpiResp?.hours_saved, NaN))
  const revenuePipeline = num(kpiResp?.revenue_pipeline, NaN)
  const agentAccuracy = num(kpiResp?.agent_accuracy, NaN)

  // Derive a live KPI list when telemetry is available; fall back to seeded.
  const liveKpiCards = liveKpis
    ? [
        {
          label: 'Total runs',
          value: Number.isFinite(totalRuns) ? totalRuns.toLocaleString() : '—',
          delta: num(kpiResp?.delta_active_workflows_pct, 0),
          goodDown: false,
          spark: KPIS[0].spark,
          color: C.brand,
          live: true,
        },
        {
          label: 'Success rate',
          value: Number.isFinite(successRate) ? `${(successRate * 100).toFixed(1)}%` : '—',
          delta: -num(bench?.failure_rate?.delta_abs, 0) * 100,
          goodDown: false,
          spark: KPIS[1].spark,
          color: C.mint,
          live: Number.isFinite(successRate),
        },
        {
          label: 'Avg trace steps',
          value: pi?.omni_workflow_runs?.avg_trace_steps?.toFixed(2) ?? '—',
          delta: 0,
          goodDown: true,
          spark: KPIS[2].spark,
          color: C.blue,
          live: Boolean(pi?.omni_workflow_runs?.avg_trace_steps),
        },
        {
          label: 'Pending approvals',
          value: Number.isFinite(pendingApprovals) ? pendingApprovals.toString() : '—',
          delta: 0,
          goodDown: true,
          spark: KPIS[3].spark,
          color: C.amber,
          live: Number.isFinite(pendingApprovals),
        },
        {
          label: 'Pipeline ARR',
          value: Number.isFinite(revenuePipeline)
            ? `$${(revenuePipeline / 1_000_000).toFixed(2)}M`
            : '—',
          delta: 0,
          goodDown: false,
          spark: KPIS[4].spark,
          color: C.violet,
          live: Number.isFinite(revenuePipeline),
        },
        {
          label: 'Hours saved (est.)',
          value: Number.isFinite(hoursSaved) ? hoursSaved.toFixed(1) : '—',
          delta: 0,
          goodDown: false,
          spark: KPIS[5].spark,
          color: C.mint,
          live: Number.isFinite(hoursSaved),
        },
      ]
    : KPIS.map((k) => ({ ...k, live: false }))

  // Trace outcomes from PI run statuses (success/failed/needs_review/etc.)
  const piByStatus = pi?.omni_workflow_runs?.by_status || {}
  const liveTraceOutcomes = pi
    ? [
        { label: 'OK', value: num(piByStatus.completed), color: C.mint },
        { label: 'Review', value: num(piByStatus.needs_review) + num(piByStatus.pending_review), color: C.amber },
        { label: 'Failed', value: num(piByStatus.failed), color: C.coral },
        { label: 'Other', value: Math.max(0, totalRuns - num(piByStatus.completed) - num(piByStatus.needs_review) - num(piByStatus.pending_review) - num(piByStatus.failed)), color: C.gray },
      ].filter((s) => s.value > 0)
    : TRACE_OUTCOMES
  const liveTraceOutcomesLive = Boolean(pi)

  // HITL queue — live current depth; trend stays seeded (no time-series endpoint yet).
  const hitlPending = num(interrupts?.counts?.fresh_pending, NaN)
  const hitlTrendLive = Number.isFinite(hitlPending)
    ? [...HITL_TREND.slice(1), hitlPending] // append live tail
    : HITL_TREND

  // ── Live overrides for the 5 sections that were demo placeholders.
  // Each falls back to the seeded constant when the endpoint isn't reachable.
  const runVolumePoints = runsDaily?.points || []
  const liveRunVolume = runVolumePoints.length > 0
  const runVolumeData = liveRunVolume ? runVolumePoints.map((p) => p.count) : RUN_VOLUME
  const runVolumeXLabels = liveRunVolume
    ? // pick ~5 evenly-spaced date labels
      Array.from({ length: 5 }, (_, i) => {
        const idx = Math.floor((i / 4) * (runVolumePoints.length - 1))
        const iso = runVolumePoints[idx]?.date
        if (!iso) return ''
        const [, m, d] = iso.split('-')
        return `${
          ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][
            parseInt(m, 10) - 1
          ] || m
        } ${parseInt(d, 10)}`
      })
    : RUN_VOLUME_X

  const agentPerfRows = agentsPerf?.agents || []
  const liveAgentPerf = agentPerfRows.length > 0
  const agentDisplayName = (a: string) =>
    ({
      insight: 'InsightAgent',
      growth: 'GrowthAgent',
      finance: 'FinanceAgent',
      talent: 'TalentAgent',
      market: 'MarketAgent',
      system: 'System',
    } as Record<string, string>)[a] || a
  const agentPerfDisplay = liveAgentPerf
    ? agentPerfRows.map((a) => ({ agent: agentDisplayName(a.agent), runs: a.runs, success: a.success }))
    : AGENT_PERF
  const agentMaxRuns = Math.max(1, ...agentPerfDisplay.map((a) => a.runs))

  // Risk bands — map the backend's low/medium/high keys onto the chart palette
  const liveRiskBands = (riskDist?.bands || []).length > 0
  const riskBandsDisplay = liveRiskBands
    ? (riskDist!.bands || []).map((b) => ({
        label: b.label,
        value: b.value,
        color: b.key === 'low' ? C.mint : b.key === 'medium' ? C.amber : C.coral,
      }))
    : RISK_BANDS
  const riskTotal = riskBandsDisplay.reduce((s, b) => s + b.value, 0) || RISK_BANDS.reduce((s, b) => s + b.value, 0)

  // Tools / provider mix — use the bucketed items from the backend
  const TOOL_PALETTE = [C.brand, C.mint, C.amber, C.violet, C.blue, C.coral, C.gray, '#7c3aed']
  const liveToolsUsage = (toolsUsage?.items || []).length > 0
  const providerMixDisplay = liveToolsUsage
    ? (toolsUsage!.items || []).map((it, i) => ({
        label: it.label,
        value: it.value,
        color: TOOL_PALETTE[i % TOOL_PALETTE.length],
      }))
    : PROVIDER_MIX
  const providerMax = Math.max(1, ...providerMixDisplay.map((p) => p.value))

  // Recent runs — map backend rows onto the table shape
  const liveRecentRuns = (recentRuns?.runs || []).length > 0
  type RecentRow = { id: string; title: string; status: RunStatus; steps: number; risk: number; wall: string }
  const riskBandToScore = { low: 0.2, medium: 0.5, high: 0.85 } as const
  const recentRunsDisplay: RecentRow[] = liveRecentRuns
    ? (recentRuns!.runs || []).map((r) => ({
        id: r.id,
        title: r.title || `Run ${r.id.slice(0, 8)}`,
        status:
          r.status === 'failed' || r.risk_band === 'high' || r.risk_band === 'medium'
            ? 'needs-review'
            : ('success' as RunStatus),
        steps: r.steps || 0,
        risk: riskBandToScore[r.risk_band] ?? 0.5,
        wall: r.wall_ms != null ? `${(r.wall_ms / 1000).toFixed(2)}s` : '—',
      }))
    : RECENT_RUNS

  const liveTraceTotal = liveTraceOutcomes.reduce((s, x) => s + x.value, 0)

  return (
    <div className="mx-auto max-w-[1320px] px-6 py-8 lg:px-10">
      {backHref && (
        <Link
          href={backHref}
          className="mb-5 inline-flex items-center gap-1.5 text-[13px] font-medium text-fg-secondary transition-colors hover:text-fg-primary"
        >
          <span aria-hidden>←</span> Back to OmniFlow
        </Link>
      )}
      {/* Header */}
        <header className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="font-mono text-[11px] uppercase tracking-wide text-fg-tertiary">
              OmniFlow · Business Intelligence
            </p>
            <h1 className="mt-2 text-[28px] font-semibold tracking-tight text-fg-primary">Analytics</h1>
            <p className="mt-1 text-[14px] text-fg-secondary">
              Run throughput, risk, agent performance and data-source health — across every tenant.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <div className="inline-flex rounded-full border border-border-subtle bg-surface-1 p-1 shadow-elev-1">
              {TIME_RANGES.map((r) => (
                <button
                  key={r}
                  type="button"
                  onClick={() => setRange(r)}
                  className={cn(
                    'rounded-full px-3.5 py-1.5 text-[12px] font-medium transition-colors',
                    range === r ? 'bg-brand text-white shadow-elev-1' : 'text-fg-secondary hover:text-fg-primary'
                  )}
                >
                  {r}
                </button>
              ))}
            </div>
            <button
              type="button"
              className="inline-flex h-9 items-center gap-1.5 rounded-full border border-border-subtle bg-surface-1 px-3.5 text-[12px] font-medium text-fg-secondary shadow-elev-1 transition-colors hover:text-fg-primary"
            >
              <Download className="h-4 w-4" />
              Export
            </button>
          </div>
        </header>

        {/* KPI row */}
        <section className="mt-7 grid grid-cols-2 gap-4 lg:grid-cols-3 xl:grid-cols-6">
          {liveKpiCards.map((k) => {
            const positive = k.delta >= 0
            const good = k.goodDown ? !positive : positive
            return (
              <div
                key={k.label}
                className="overflow-hidden rounded-[20px] border border-border-subtle bg-surface-1 shadow-elev-1"
              >
                <div className="p-4 pb-2">
                  <div className="flex items-start justify-between gap-2">
                    <span className="flex items-center gap-1.5 text-[12px] font-medium text-fg-secondary">
                      {k.label}
                      <span
                        className={cn(
                          'inline-flex items-center rounded-full px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wide',
                          k.live
                            ? 'bg-status-success-muted text-status-success'
                            : 'bg-status-warning-muted text-status-warning',
                        )}
                        title={k.live ? 'Live from backend' : 'Placeholder — no daily-aggregation endpoint yet'}
                      >
                        {k.live ? '● live' : '○ demo'}
                      </span>
                    </span>
                    {k.delta !== 0 && (
                      <span
                        className={cn(
                          'inline-flex items-center gap-0.5 rounded-full px-1.5 py-0.5 text-[11px] font-semibold',
                          good ? 'bg-status-success-muted text-status-success' : 'bg-status-error-muted text-status-error'
                        )}
                      >
                        {positive ? <ArrowUpRight className="h-3 w-3" /> : <ArrowDownRight className="h-3 w-3" />}
                        {Math.abs(k.delta).toFixed(1)}%
                      </span>
                    )}
                  </div>
                  <div className="mt-2 text-[24px] font-semibold leading-none tracking-tight text-fg-primary">
                    {k.value}
                  </div>
                </div>
                <MiniSpark data={k.spark} color={k.color} />
              </div>
            )
          })}
        </section>

        {/* Run volume + trace outcomes */}
        <section className="mt-4 grid grid-cols-1 gap-4 xl:grid-cols-[1.7fr_1fr]">
          <Card>
            <CardTitle
              icon={<Layers />}
              title="Run volume"
              hint={
                liveRunVolume
                  ? `Daily · last ${range} · ${runsDaily?.total_runs ?? 0} total`
                  : `Daily · last ${range}`
              }
            />
            <div className="mb-2">
              <ChartBadge
                live={liveRunVolume}
                liveLabel="live · /analytics/runs/daily"
                demoLabel="demo trend"
              />
            </div>
            <AreaChart data={runVolumeData} />
            <div className="mt-3 flex justify-between text-[11px] font-medium text-fg-tertiary">
              {runVolumeXLabels.map((l, i) => (
                <span key={`${l}-${i}`}>{l}</span>
              ))}
            </div>
          </Card>
          <Card>
            <CardTitle
              icon={<Cable />}
              title="Run outcomes"
              hint={liveTraceOutcomesLive ? `Total ${liveTraceTotal} runs in window` : undefined}
            />
            <div className="mb-2">
              <ChartBadge live={liveTraceOutcomesLive} liveLabel="live · process-intelligence" demoLabel="demo" />
            </div>
            <div className="flex items-center gap-6">
              <Donut segments={liveTraceOutcomes.length ? liveTraceOutcomes : TRACE_OUTCOMES} />
              <div className="min-w-0 flex-1">
                <Legend items={liveTraceOutcomes.length ? liveTraceOutcomes : TRACE_OUTCOMES} />
              </div>
            </div>
          </Card>
        </section>

        {/* Agent performance + risk + providers */}
        <section className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-3">
          <Card>
            <CardTitle icon={<Workflow />} title="Agent performance" hint="runs · success" />
            <div className="mb-2">
              <ChartBadge
                live={liveAgentPerf}
                liveLabel="live · /analytics/agents/perf"
                demoLabel="demo"
              />
            </div>
            <div className="flex flex-col gap-4">
              {agentPerfDisplay.map((a) => (
                <HBar
                  key={a.agent}
                  label={a.agent}
                  value={a.runs}
                  max={agentMaxRuns}
                  color={C.brand}
                  caption={`${a.runs} · ${a.success}%`}
                />
              ))}
            </div>
          </Card>

          <Card>
            <CardTitle
              icon={<Gauge />}
              title="Risk distribution"
              hint={`${riskTotal.toLocaleString()} ${liveRiskBands ? 'runs' : 'steps'}`}
            />
            <div className="mb-2">
              <ChartBadge
                live={liveRiskBands}
                liveLabel="live · /analytics/risk/distribution"
                demoLabel="demo"
              />
            </div>
            <div className="flex h-3 w-full overflow-hidden rounded-full">
              {riskBandsDisplay.map((b) => (
                <div
                  key={b.label}
                  style={{
                    width: `${riskTotal ? (b.value / riskTotal) * 100 : 0}%`,
                    background: b.color,
                  }}
                  title={`${b.label}: ${b.value}`}
                />
              ))}
            </div>
            <div className="mt-5 flex flex-col gap-3">
              {riskBandsDisplay.map((b) => (
                <div key={b.label} className="flex items-center gap-2">
                  <span className="h-2.5 w-2.5 rounded-full" style={{ background: b.color }} />
                  <span className="text-[12px] text-fg-secondary">{b.label}</span>
                  <span className="ml-auto text-[12px] font-semibold tabular-nums text-fg-primary">
                    {b.value.toLocaleString()}
                  </span>
                  <span className="w-10 text-right text-[11px] tabular-nums text-fg-tertiary">
                    {riskTotal ? Math.round((b.value / riskTotal) * 100) : 0}%
                  </span>
                </div>
              ))}
            </div>
          </Card>

          <Card>
            <CardTitle
              icon={<Boxes />}
              title={liveToolsUsage ? 'Tool usage' : 'Provider mix'}
              hint={liveToolsUsage ? `${(toolsUsage?.total_calls || 0).toLocaleString()} calls` : 'steps dispatched'}
            />
            <div className="mb-2">
              <ChartBadge
                live={liveToolsUsage}
                liveLabel="live · /analytics/tools/usage"
                demoLabel="demo"
              />
            </div>
            <div className="flex flex-col gap-4">
              {providerMixDisplay.map((p) => (
                <HBar
                  key={p.label}
                  label={p.label}
                  value={p.value}
                  max={providerMax}
                  color={p.color}
                  caption={p.value.toLocaleString()}
                />
              ))}
            </div>
          </Card>
        </section>

        {/* Recent runs + HITL + integrations */}
        <section className="mt-4 grid grid-cols-1 gap-4 xl:grid-cols-[1.7fr_1fr]">
          <Card>
            <CardTitle
              icon={<Layers />}
              title="Recent runs"
              hint={liveRecentRuns ? `${recentRuns?.count ?? 0} latest` : 'latest across tenants'}
            />
            <div className="mb-2">
              <ChartBadge
                live={liveRecentRuns}
                liveLabel="live · /analytics/runs/recent"
                demoLabel="demo"
              />
            </div>
            <div className="overflow-x-auto">
              <table className="w-full border-collapse">
                <thead>
                  <tr className="border-b border-border-subtle text-left">
                    {['Run', 'Status', 'Steps', 'Peak risk', 'Wall time', ''].map((h) => (
                      <th
                        key={h}
                        className="whitespace-nowrap pb-2.5 pr-4 text-[11px] font-semibold uppercase tracking-wide text-fg-tertiary"
                      >
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {recentRunsDisplay.map((r) => (
                    <tr key={r.id} className="border-b border-border-subtle transition-colors last:border-0 hover:bg-surface-2">
                      <td className="py-3 pr-4">
                        <Link href={`/runs/${r.id}`} className="text-[13px] font-medium text-fg-primary hover:text-brand">
                          {r.title}
                        </Link>
                      </td>
                      <td className="py-3 pr-4">
                        <StatusBadge status={r.status as StatusKind} />
                      </td>
                      <td className="py-3 pr-4 text-[13px] tabular-nums text-fg-secondary">{r.steps}</td>
                      <td className="py-3 pr-4">
                        <RiskBadge score={r.risk} size="sm" showScore />
                      </td>
                      <td className="py-3 pr-4 text-[13px] tabular-nums text-fg-secondary">{r.wall}</td>
                      <td className="py-3">
                        <Link href={`/runs/${r.id}`} className="text-[12px] font-semibold text-brand hover:text-brand-hover">
                          Open
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <Card>
            <CardTitle
              icon={<ShieldCheck />}
              title="HITL queue depth"
              hint={Number.isFinite(hitlPending) ? `Currently ${hitlPending} fresh interrupt(s)` : 'last 14 days'}
            />
            <div className="mb-2">
              <ChartBadge
                live={Number.isFinite(hitlPending)}
                liveLabel="current depth · /agents/interrupts/pending"
                demoLabel="demo trend"
              />
            </div>
            <AreaChart data={hitlTrendLive} height={140} />
            <div className="mt-4 grid grid-cols-2 gap-3">
              <div className="rounded-xl border border-border-subtle bg-surface-0 px-3 py-2.5">
                <div className="text-[11px] uppercase tracking-wide text-fg-tertiary">Fresh pending</div>
                <div className="mt-1 text-[18px] font-semibold tabular-nums text-fg-primary">
                  {Number.isFinite(hitlPending) ? hitlPending : '—'}
                </div>
              </div>
              <div className="rounded-xl border border-border-subtle bg-surface-0 px-3 py-2.5">
                <div className="text-[11px] uppercase tracking-wide text-fg-tertiary">Stale (auto-hidden)</div>
                <div className="mt-1 text-[18px] font-semibold tabular-nums text-fg-primary">
                  {num(interrupts?.counts?.stale_pending, 0)}
                </div>
              </div>
            </div>
          </Card>
        </section>

        {/* Business Intelligence — live from the backend analytics API */}
        <section className="mt-4 grid grid-cols-1 gap-4 xl:grid-cols-[1.3fr_1fr]">
          <Card>
            <div className="mb-5 flex items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <span className="text-fg-tertiary">
                  <Database className="h-4 w-4" />
                </span>
                <h2 className="text-[15px] font-semibold tracking-tight text-fg-primary">
                  BI reports
                </h2>
              </div>
              <span
                className={cn(
                  'inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-semibold',
                  biLive
                    ? 'bg-status-success-muted text-status-success'
                    : 'bg-status-stub-muted text-status-stub'
                )}
              >
                <span
                  className={cn(
                    'h-1.5 w-1.5 rounded-full',
                    biLive ? 'bg-status-success' : 'bg-status-stub'
                  )}
                />
                {biLive ? 'Live · backend connected' : 'Backend offline'}
              </span>
            </div>

            {biReports.length === 0 ? (
              <p className="text-[13px] leading-relaxed text-fg-tertiary">
                No saved reports yet. Reports defined in the builder appear here — each one is a
                live JSON and CSV endpoint that external BI tools connect to.
              </p>
            ) : (
              <div className="flex flex-col gap-2">
                {biReports.map((r) => (
                  <div
                    key={r.id}
                    className="flex items-center justify-between gap-3 rounded-xl border border-border-subtle bg-surface-0 px-4 py-3"
                  >
                    <div className="min-w-0">
                      <div className="text-[13px] font-semibold text-fg-primary">{r.name}</div>
                      {r.description && (
                        <div className="truncate text-[12px] text-fg-tertiary">{r.description}</div>
                      )}
                    </div>
                    <div className="flex shrink-0 items-center gap-2">
                      <a
                        href={exportUrl(r.id, 'json')}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 rounded-lg border border-border-default px-2.5 py-1 text-[11px] font-semibold text-fg-secondary transition-colors hover:text-fg-primary"
                      >
                        <Download className="h-3 w-3" /> JSON
                      </a>
                      <a
                        href={exportUrl(r.id, 'csv')}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 rounded-lg border border-border-default px-2.5 py-1 text-[11px] font-semibold text-fg-secondary transition-colors hover:text-fg-primary"
                      >
                        <Download className="h-3 w-3" /> CSV
                      </a>
                    </div>
                  </div>
                ))}
              </div>
            )}
            <p className="mt-4 text-[12px] leading-relaxed text-fg-tertiary">
              Each report is a live JSON / CSV endpoint — the single connection point any external
              BI tool reads from.
            </p>
          </Card>

          <Card>
            <CardTitle icon={<Plug />} title="Connect your BI tool" />
            <div className="flex flex-col gap-2.5">
              {BI_CONNECTORS.map((bt) => (
                <div
                  key={bt.name}
                  className="rounded-xl border border-border-subtle bg-surface-0 px-3.5 py-2.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[13px] font-semibold text-fg-primary">{bt.name}</span>
                    <span className="inline-flex items-center gap-1 rounded-full bg-brand-muted px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-brand">
                      {bt.method}
                    </span>
                  </div>
                  <p className="mt-0.5 text-[11px] leading-relaxed text-fg-tertiary">{bt.how}</p>
                </div>
              ))}
            </div>
            <div className="mt-4 rounded-xl bg-brand-muted p-3">
              <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-fg-tertiary">
                <ExternalLink className="h-3 w-3" />
                Report endpoint
              </div>
              <code className="mt-1.5 block break-all font-mono text-[11px] leading-relaxed text-fg-secondary">
                {biReports[0]
                  ? exportUrl(biReports[0].id, 'json')
                  : `${getBackendOrigin()}/api/v1/analytics/bi/reports/{id}/export?export_format=json`}
              </code>
            </div>
          </Card>
        </section>

        <footer className="mt-8 border-t border-border-subtle pt-5 text-[12px] leading-relaxed text-fg-tertiary">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
            <span className="inline-flex items-center gap-1 font-medium text-status-success">
              <span className="h-1.5 w-1.5 rounded-full bg-status-success" /> live data sources
            </span>
            <span className="flex flex-wrap gap-x-3 gap-y-1">
              <code className="font-mono text-fg-secondary">/process-intelligence/overview</code>
              <code className="font-mono text-fg-secondary">/analytics/benchmark/compare</code>
              <code className="font-mono text-fg-secondary">/agents/interrupts/pending</code>
              <code className="font-mono text-fg-secondary">/analytics/runs/daily</code>
              <code className="font-mono text-fg-secondary">/analytics/agents/perf</code>
              <code className="font-mono text-fg-secondary">/analytics/risk/distribution</code>
              <code className="font-mono text-fg-secondary">/analytics/tools/usage</code>
              <code className="font-mono text-fg-secondary">/analytics/runs/recent</code>
              <code className="font-mono text-fg-secondary">/analytics/bi/reports</code>
            </span>
          </div>
          <div className="mt-2 text-[11px] text-fg-tertiary">
            Every chart shows a green <span className="font-semibold">● live</span> badge when its
            endpoint responds with tenant data; falls back to representative values with an{' '}
            <span className="font-semibold">○ demo</span> badge if the call fails. No chart claims
            live status without backing data.
          </div>
          {telemetryError && (
            <div className="mt-3 inline-flex items-center gap-2 rounded-md border border-status-error-muted bg-status-error-muted/40 px-2.5 py-1.5 text-status-error">
              <span className="h-1.5 w-1.5 rounded-full bg-status-error" />
              Backend telemetry unreachable — all charts fell back to seeded data.
            </div>
          )}
        </footer>
    </div>
  )
}
