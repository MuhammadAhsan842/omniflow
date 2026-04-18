/**
 * Planning — Kanban columns + Gantt-style timeline + forecast + mention inbox (executive APIs).
 */
'use client'

import React, { useCallback, useEffect, useState } from 'react'
import { AppLayout } from '@/components/Layout'
import { Card, Badge, Button, EmptyState } from '@/components/UIComponents'
import { apiClient } from '@/services/apiClient'
import dayjs from 'dayjs'

type KanbanCol = { id: string; title: string; count: number }
type GanttItem = { id: string; name: string; status: string; start: string | null; end: string | null }
type Notif = { id: string; kind: string; title: string; body: string; read_at: string | null; created_at: string | null }

function ForecastPanel({ forecast, loading }: { forecast: unknown; loading: boolean }) {
  if (loading && forecast == null) {
    return <p className="text-sm text-txt-muted">Loading…</p>
  }
  const f = forecast as {
    forecast?: Array<{ date?: string; value?: number; label?: string }>
    summary?: string
    message?: string
  } | null
  const series = Array.isArray(f?.forecast) ? f!.forecast! : []
  if (series.length === 0) {
    return (
      <EmptyState
        title="Not enough data yet"
        description="Run a few workflows and the executive API will project run-rate trends here."
      />
    )
  }
  const maxV = Math.max(...series.map((x) => Number(x.value) || 0), 1)
  return (
    <div className="space-y-4">
      {(f?.summary || f?.message) && (
        <p className="text-[13px] text-txt-secondary leading-relaxed">{f.summary || f.message}</p>
      )}
      <div className="flex items-end gap-1 h-28 px-1 border border-line rounded-[var(--radius-md)] bg-bg-void p-2">
        {series.slice(0, 14).map((pt, i) => {
          const v = Number(pt.value) || 0
          const h = Math.round((v / maxV) * 100)
          return (
            <div key={i} className="flex-1 flex flex-col items-center gap-1 min-w-0">
              <div
                className="w-full rounded-t-sm min-h-[4px]"
                style={{
                  height: `${Math.max(8, h)}%`,
                  background: 'linear-gradient(180deg, var(--brand-light), var(--brand-solid))',
                }}
                title={pt.label || pt.date || String(v)}
              />
              <span className="text-[9px] text-txt-muted truncate w-full text-center">
                {(pt.date || '').slice(5, 10) || i + 1}
              </span>
            </div>
          )
        })}
      </div>
    </div>
  )
}

export default function PlanningPage() {
  const [kanban, setKanban] = useState<KanbanCol[]>([])
  const [gantt, setGantt] = useState<GanttItem[]>([])
  const [forecast, setForecast] = useState<unknown>(null)
  const [notifs, setNotifs] = useState<Notif[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [dataOpsLog, setDataOpsLog] = useState<string>('')
  const [lgLog, setLgLog] = useState<string>('')

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const [kb, gt, fc, n] = await Promise.all([
        apiClient.getExecutiveKanbanBoard(30),
        apiClient.getExecutiveGanttTasks(40),
        apiClient.getExecutivePredictiveForecast(21, 7),
        apiClient.getExecutiveNotifications(false, 30),
      ])
      setKanban((kb?.columns as KanbanCol[]) || [])
      setGantt((gt?.items as GanttItem[]) || [])
      setForecast(fc)
      setNotifs((n?.items as Notif[]) || [])
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : 'Failed to load planning data'
      setError(msg)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  const ganttRangeMs = () => {
    const now = dayjs()
    const starts = gantt.map((g) => (g.start ? dayjs(g.start).valueOf() : now.subtract(1, 'day').valueOf()))
    const ends = gantt.map((g) => (g.end ? dayjs(g.end).valueOf() : now.valueOf()))
    const minT = Math.min(...starts, now.subtract(7, 'day').valueOf())
    const maxT = Math.max(...ends, now.add(1, 'day').valueOf())
    return { minT, maxT, span: Math.max(1, maxT - minT) }
  }

  const barStyle = (g: GanttItem) => {
    const { minT, span } = ganttRangeMs()
    const s = g.start ? dayjs(g.start).valueOf() : minT
    const e = g.end ? dayjs(g.end).valueOf() : dayjs().valueOf()
    const left = ((s - minT) / span) * 100
    const width = Math.max(2, ((e - s) / span) * 100)
    return { left: `${left}%`, width: `${width}%` }
  }

  return (
    <AppLayout>
      <div className="max-w-[1400px] mx-auto space-y-6 w-full">
        <div className="page-header !mb-6">
          <div>
            <h1 className="page-title">Planning</h1>
            <p className="page-subtitle">
              Kanban-style columns, timeline, forecast, and notification inbox.
            </p>
          </div>
          <Button variant="secondary" onClick={() => void load()} disabled={loading}>
            {loading ? 'Loading…' : 'Refresh'}
          </Button>
        </div>

        {error && (
          <Card className="border border-red-500/30 bg-red-500/5">
            <p className="text-sm text-red-300">{error}</p>
          </Card>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
          {(kanban.length ? kanban : []).map((col) => (
            <Card key={col.id} className="p-4 border border-line">
              <div className="flex items-center justify-between mb-3">
                <span className="text-sm font-medium text-txt-primary">{col.title}</span>
                <Badge>{col.count}</Badge>
              </div>
              <div className="progress-track">
                <div
                  className="progress-fill"
                  style={{ width: `${Math.min(100, col.count * 5)}%`, background: 'var(--accent-blue)' }}
                />
              </div>
            </Card>
          ))}
        </div>

        <Card className="p-4 border border-line">
          <h2 className="text-lg font-medium text-txt-primary mb-3">Gantt (workflow runs)</h2>
          <div className="space-y-2">
            {gantt.length === 0 && !loading && (
              <p className="text-sm text-txt-muted">No runs in window — trigger workflows to see bars.</p>
            )}
            {gantt.map((g) => (
              <div key={g.id} className="relative h-9 flex items-center">
                <div className="w-40 shrink-0 text-xs text-txt-muted truncate pr-2" title={g.name}>
                  {g.status}
                </div>
                <div className="flex-1 h-6 bg-bg-base rounded relative">
                  <div
                    className="absolute top-1 h-4 rounded bg-emerald/50 border border-emerald/30"
                    style={barStyle(g)}
                  />
                </div>
              </div>
            ))}
          </div>
        </Card>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <Card className="p-4 border border-line">
            <h2 className="text-lg font-medium text-txt-primary mb-3">Predictive forecast</h2>
            <ForecastPanel forecast={forecast} loading={loading} />
          </Card>

          <Card className="p-4 border border-line">
            <h2 className="text-lg font-medium text-txt-primary mb-2">Mention inbox</h2>
            <ul className="space-y-2 max-h-64 overflow-y-auto">
              {notifs.length === 0 && !loading && (
                <li className="text-sm text-txt-muted">No notifications.</li>
              )}
              {notifs.map((n) => (
                <li
                  key={n.id}
                  className="text-sm border border-line rounded-md p-2 flex justify-between gap-2"
                >
                  <div>
                    <div className="font-medium text-txt-primary">{n.title}</div>
                    <div className="text-txt-muted line-clamp-2">{n.body}</div>
                  </div>
                  {!n.read_at && (
                    <Button
                      variant="ghost"
                      className="shrink-0 text-xs"
                      onClick={async () => {
                        await apiClient.markExecutiveNotificationRead(n.id)
                        void load()
                      }}
                    >
                      Mark read
                    </Button>
                  )}
                </li>
              ))}
            </ul>
          </Card>
        </div>

        <Card className="p-4 border border-line space-y-3">
          <h2 className="text-lg font-medium text-txt-primary">Developer tools</h2>
          <p className="text-[12px] text-txt-muted">
            Sample probes for local debugging — responses open below.
          </p>
          <div className="flex flex-wrap gap-2">
            <Button
              variant="secondary"
              onClick={async () => {
                try {
                  const r = await apiClient.runDataOpsSelfVerify({
                    plan_text: 'Sum values in data.rows',
                    python_expr: 'sum(data.get("rows") or [])',
                    sample_data: { rows: [1, 2, 3, 4] },
                    expectation_hint: 'Expect 10',
                  })
                  setDataOpsLog(JSON.stringify(r, null, 2))
                } catch (e: unknown) {
                  setDataOpsLog(String(e))
                }
              }}
            >
              Run DataOps self-verify (sample)
            </Button>
            <Button
              variant="secondary"
              onClick={async () => {
                try {
                  const r = await apiClient.runLangGraphDemo('omniflow-planning')
                  setLgLog(JSON.stringify(r, null, 2))
                } catch (e: unknown) {
                  setLgLog(String(e))
                }
              }}
            >
              Run LangGraph demo
            </Button>
          </div>
          {dataOpsLog && (
            <pre className="text-xs font-mono text-txt-secondary overflow-auto max-h-48 bg-bg-void border border-line p-3 rounded-[var(--radius-md)]">
              {dataOpsLog}
            </pre>
          )}
          {lgLog && (
            <pre className="text-xs font-mono text-txt-secondary overflow-auto max-h-48 bg-bg-void border border-line p-3 rounded-[var(--radius-md)]">
              {lgLog}
            </pre>
          )}
        </Card>
      </div>
    </AppLayout>
  )
}
