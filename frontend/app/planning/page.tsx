'use client'

import React, { useCallback, useEffect, useMemo, useState } from 'react'
import { AppLayout } from '@/components/Layout'
import { apiClient } from '@/services/apiClient'
import dayjs from 'dayjs'

type KanbanCol = { id: string; title: string; count: number }
type GanttItem = { id: string; name: string; status: string; start: string | null; end: string | null }
type Notif = { id: string; kind: string; title: string; body: string; read_at: string | null; created_at: string | null }

type TabId = 'running' | 'pending' | 'failed' | 'completed'

const TABS: { id: TabId; label: string; kanbanKey: string }[] = [
  { id: 'running', label: 'Running workflows', kanbanKey: 'running' },
  { id: 'pending', label: 'Pending approvals', kanbanKey: 'pending_approvals' },
  { id: 'failed', label: 'Failed', kanbanKey: 'failed' },
  { id: 'completed', label: 'Completed', kanbanKey: 'completed' },
]

function tabCountColor(tabId: TabId, count: number): { bg: string; text: string } {
  if (count === 0) return { bg: 'var(--bg-surface-3)', text: 'var(--text-tertiary)' }
  if (tabId === 'pending') return { bg: 'rgba(245,158,11,0.15)', text: '#f59e0b' }
  if (tabId === 'failed') return { bg: 'rgba(239,68,68,0.15)', text: '#ef4444' }
  if (tabId === 'completed') return { bg: 'rgba(34,197,94,0.15)', text: '#22c55e' }
  return { bg: '#1e2536', text: 'var(--text-secondary)' }
}

function tabActiveColor(tabId: TabId, count: number): string | undefined {
  if (count === 0) return undefined
  if (tabId === 'pending') return '#f59e0b'
  if (tabId === 'failed') return '#ef4444'
  return undefined
}

function ganttBarColor(status: string): string {
  const s = status.toLowerCase()
  if (s.includes('run')) return '#3b82f6'
  if (s.includes('fail') || s.includes('error')) return '#ef4444'
  if (s.includes('pend') || s.includes('wait') || s.includes('approv')) return '#f59e0b'
  return '#22c55e'
}

function ganttBarOpacity(status: string): number {
  const s = status.toLowerCase()
  if (s.includes('run')) return 1
  if (s.includes('fail')) return 0.9
  if (s.includes('pend')) return 0.8
  return 0.8
}

function ForecastPanel({ forecast, loading }: { forecast: unknown; loading: boolean }) {
  if (loading && forecast == null) return null

  const f = forecast as {
    forecast?: Array<{ date?: string; value?: number; label?: string }>
    summary?: string
    message?: string
  } | null

  const series = Array.isArray(f?.forecast) ? f!.forecast! : []
  const values = series.map((x) => Number(x.value) || 0)
  const allZero = values.every((v) => v === 0)

  if (series.length === 0 || allZero) {
    return (
      <div className="plan-forecast-empty">
        <p>No forecast data for this period</p>
        <p className="plan-forecast-empty-sub">Forecast builds as workflow runs complete.</p>
      </div>
    )
  }

  const maxV = Math.max(...values, 1)
  const minV = Math.min(...values)
  const pts = series.slice(0, 14)
  const w = 100
  const h = 100
  const points = pts.map((pt, i) => {
    const x = (i / Math.max(pts.length - 1, 1)) * w
    const y = h - ((Number(pt.value) || 0) / maxV) * h
    return `${x},${y}`
  })
  const linePath = `M${points.join(' L')}`
  const areaPath = `${linePath} L${w},${h} L0,${h} Z`

  return (
    <div className="plan-forecast-chart">
      <div className="plan-forecast-annotations">
        <span className="plan-forecast-max">{maxV}</span>
        <span className="plan-forecast-min">{minV}</span>
      </div>
      <svg viewBox={`0 0 ${w} ${h}`} preserveAspectRatio="none" className="plan-forecast-svg">
        <defs>
          <linearGradient id="forecastGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="rgba(79,70,229,0.2)" />
            <stop offset="100%" stopColor="rgba(79,70,229,0)" />
          </linearGradient>
        </defs>
        <path d={areaPath} fill="url(#forecastGrad)" />
        <path d={linePath} fill="none" stroke="#4f46e5" strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
      </svg>
      <div className="plan-forecast-dates">
        {pts.filter((_, i) => i === 0 || i === pts.length - 1 || i % 3 === 0).map((pt, i) => (
          <span key={i}>{(pt.date || '').slice(5, 10)}</span>
        ))}
      </div>
      {(f?.summary || f?.message) && (
        <p className="plan-forecast-summary">{f.summary || f.message}</p>
      )}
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
  const [activeTab, setActiveTab] = useState<TabId>('running')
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

  useEffect(() => { void load() }, [load])

  const tabCounts = useMemo(() => {
    const map: Record<string, number> = {}
    for (const col of kanban) {
      map[col.id] = col.count
      map[col.title.toLowerCase().replace(/\s+/g, '_')] = col.count
    }
    return map
  }, [kanban])

  const getCount = (tab: typeof TABS[number]) => {
    return tabCounts[tab.kanbanKey] ?? tabCounts[tab.id] ?? 0
  }

  const pendingCount = getCount(TABS[1])
  const completedCount = getCount(TABS[3])

  const subtitleParts: string[] = []
  if (pendingCount > 0) subtitleParts.push(`${pendingCount} approval${pendingCount !== 1 ? 's' : ''} waiting`)
  if (completedCount > 0) subtitleParts.push(`${completedCount} workflow${completedCount !== 1 ? 's' : ''} completed`)

  const ganttRange = useMemo(() => {
    const now = dayjs()
    const starts = gantt.map((g) => (g.start ? dayjs(g.start).valueOf() : now.subtract(1, 'day').valueOf()))
    const ends = gantt.map((g) => (g.end ? dayjs(g.end).valueOf() : now.valueOf()))
    const minT = Math.min(...starts, now.subtract(7, 'day').valueOf())
    const maxT = Math.max(...ends, now.add(1, 'day').valueOf())
    return { minT, maxT, span: Math.max(1, maxT - minT) }
  }, [gantt])

  const barStyle = (g: GanttItem) => {
    const s = g.start ? dayjs(g.start).valueOf() : ganttRange.minT
    const e = g.end ? dayjs(g.end).valueOf() : dayjs().valueOf()
    const left = ((s - ganttRange.minT) / ganttRange.span) * 100
    const width = Math.max(2, ((e - s) / ganttRange.span) * 100)
    return { left: `${left}%`, width: `${width}%` }
  }

  const todayPercent = useMemo(() => {
    const now = dayjs().valueOf()
    return ((now - ganttRange.minT) / ganttRange.span) * 100
  }, [ganttRange])

  const rangeLabel = useMemo(() => {
    return `${dayjs(ganttRange.minT).format('MMM D')} – ${dayjs(ganttRange.maxT).format('MMM D')}`
  }, [ganttRange])

  const filteredGantt = useMemo(() => {
    return gantt.filter((g) => {
      const s = g.status.toLowerCase()
      if (activeTab === 'running') return s.includes('run') || s.includes('active')
      if (activeTab === 'pending') return s.includes('pend') || s.includes('wait') || s.includes('approv')
      if (activeTab === 'failed') return s.includes('fail') || s.includes('error')
      if (activeTab === 'completed') return s.includes('complet') || s.includes('done') || s.includes('success')
      return true
    })
  }, [gantt, activeTab])

  const showAllGantt = gantt.length > 0 && filteredGantt.length === 0

  return (
    <AppLayout>
      <div className="plan-page">
        {/* Header */}
        <div className="plan-header">
          <div>
            <h1 className="plan-title">Planning</h1>
            {subtitleParts.length > 0 && (
              <p className="plan-subtitle">{subtitleParts.join(' · ')}</p>
            )}
          </div>
          <button
            type="button"
            className="plan-refresh-btn"
            onClick={() => void load()}
            disabled={loading}
          >
            <svg
              width="14" height="14" viewBox="0 0 24 24" fill="none"
              stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"
              className={loading ? 'plan-spin' : ''}
            >
              <polyline points="23 4 23 10 17 10" />
              <path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10" />
            </svg>
            Refresh
          </button>
        </div>

        {error && (
          <div className="plan-error">
            <p>{error}</p>
          </div>
        )}

        {/* Tabs */}
        <div className="plan-tabs">
          {TABS.map((tab) => {
            const count = getCount(tab)
            const isActive = activeTab === tab.id
            const colors = tabCountColor(tab.id, count)
            const activeColor = isActive ? tabActiveColor(tab.id, count) : undefined

            return (
              <button
                key={tab.id}
                type="button"
                className={`plan-tab ${isActive ? 'active' : ''}`}
                onClick={() => setActiveTab(tab.id)}
                style={activeColor ? { '--tab-active-color': activeColor } as React.CSSProperties : undefined}
              >
                <span className="plan-tab-label" style={activeColor ? { color: activeColor } : undefined}>
                  {tab.label}
                </span>
                <span
                  className="plan-tab-count"
                  style={{ background: colors.bg, color: colors.text }}
                >
                  {count === 0 ? '—' : count}
                </span>
              </button>
            )
          })}
        </div>

        {/* Gantt */}
        <div className="plan-gantt-section">
          <div className="plan-section-header-row">
            <span className="plan-section-label">Timeline</span>
            {gantt.length > 0 && <span className="plan-section-meta">{rangeLabel}</span>}
          </div>

          <div className="plan-gantt-body">
            {gantt.length === 0 && !loading ? (
              <div className="plan-gantt-empty">
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="var(--text-tertiary)" strokeWidth="1.5">
                  <rect x="3" y="4" width="18" height="18" rx="2" />
                  <line x1="16" y1="2" x2="16" y2="6" />
                  <line x1="8" y1="2" x2="8" y2="6" />
                  <line x1="3" y1="10" x2="21" y2="10" />
                </svg>
                <p className="plan-gantt-empty-title">No timeline data available</p>
                <p className="plan-gantt-empty-sub">Workflow runs will appear here once start and end dates are recorded.</p>
              </div>
            ) : (
              <div className="plan-gantt-rows">
                {/* Today line */}
                {todayPercent > 0 && todayPercent < 100 && (
                  <div className="plan-gantt-today" style={{ left: `calc(240px + (100% - 300px) * ${todayPercent / 100})` }}>
                    <span className="plan-gantt-today-label">Today</span>
                  </div>
                )}

                {(showAllGantt ? gantt : filteredGantt).map((g) => {
                  const style = barStyle(g)
                  const color = ganttBarColor(g.status)
                  const opacity = ganttBarOpacity(g.status)
                  const isRunning = g.status.toLowerCase().includes('run')
                  return (
                    <div key={g.id} className="plan-gantt-row">
                      <div className="plan-gantt-label" title={g.name || g.id}>
                        <span className="plan-gantt-name">{g.name || 'Unnamed run'}</span>
                        <span
                          className="plan-gantt-status-pill"
                          style={{
                            background: `${color}20`,
                            color: color,
                          }}
                        >
                          {g.status}
                        </span>
                      </div>
                      <div className="plan-gantt-track">
                        <div
                          className={`plan-gantt-bar ${isRunning ? 'running' : ''}`}
                          style={{
                            left: style.left,
                            width: style.width,
                            background: color,
                            opacity,
                          }}
                        />
                      </div>
                      <div className="plan-gantt-end">
                        {g.end ? dayjs(g.end).format('MMM D') : '—'}
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </div>
        </div>

        {/* Bottom: Forecast + Mentions */}
        <div className="plan-bottom-grid">
          <div className="plan-forecast-section">
            <div className="plan-section-header-row">
              <span className="plan-section-label">Predictive forecast</span>
              <span className="plan-section-meta">Last 7 days</span>
            </div>
            <ForecastPanel forecast={forecast} loading={loading} />
          </div>

          <div className="plan-mentions-section">
            <div className="plan-section-header-row">
              <span className="plan-section-label">
                Mentions
                {notifs.length > 0 && (
                  <span className="plan-mention-count">{notifs.length}</span>
                )}
              </span>
              {notifs.length > 0 && (
                <button className="plan-mark-read-btn">Mark all read</button>
              )}
            </div>

            <div className="plan-mentions-body">
              {notifs.length === 0 && !loading ? (
                <div className="plan-mentions-empty">
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="var(--text-tertiary)" strokeWidth="1.5">
                    <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9" />
                    <path d="M13.73 21a2 2 0 0 1-3.46 0" />
                  </svg>
                  <p className="plan-mentions-empty-title">No mentions yet</p>
                  <p className="plan-mentions-empty-sub">
                    You&apos;ll be notified here when someone @mentions you in a workflow or comment.
                  </p>
                </div>
              ) : (
                <ul className="plan-mentions-list">
                  {notifs.map((n) => (
                    <li key={n.id} className="plan-mention-row">
                      <div className="plan-mention-avatar">
                        {(n.title || 'N')[0].toUpperCase()}
                      </div>
                      <div className="plan-mention-body">
                        <div className="plan-mention-name">{n.title}</div>
                        <div className="plan-mention-text">{n.body}</div>
                      </div>
                      <div className="plan-mention-meta">
                        {n.created_at ? dayjs(n.created_at).format('MMM D') : ''}
                        {!n.read_at && (
                          <button
                            className="plan-mention-read-btn"
                            onClick={async () => {
                              await apiClient.markExecutiveNotificationRead(n.id)
                              void load()
                            }}
                          >
                            Mark read
                          </button>
                        )}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>

      </div>
    </AppLayout>
  )
}
