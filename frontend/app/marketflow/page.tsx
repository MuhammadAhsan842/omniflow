'use client'

import React, { useEffect, useState } from 'react'
import { AppLayout } from '@/components/Layout'
import { StatCard, Card, Badge, Button, EmptyState } from '@/components/UIComponents'
import { apiClient } from '@/services/apiClient'
import { formatThousands } from '@/lib/format'

type BIItem = { id?: string; name?: string; description?: string | null; updated_at?: string | null }

export default function MarketFlowPage() {
  const [loading, setLoading] = useState(true)
  const [reports, setReports] = useState<BIItem[]>([])
  const [cc, setCc] = useState<Record<string, unknown> | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let mounted = true
    ;(async () => {
      setLoading(true)
      setError(null)
      try {
        const [bi, command] = await Promise.all([
          apiClient.listAnalyticsBiReports(true).catch(() => ({ items: [] })),
          apiClient.getExecutiveCommandCenter(30).catch(() => null),
        ])
        if (!mounted) return
        setCc(command && typeof command === 'object' ? command : null)
        const raw = bi && typeof bi === 'object' && bi !== null && 'items' in bi ? (bi as { items?: unknown }).items : []
        setReports(Array.isArray(raw) ? (raw as BIItem[]) : [])
      } catch (e) {
        if (mounted) setError(e instanceof Error ? e.message : 'Failed to load MarketFlow data')
      } finally {
        if (mounted) setLoading(false)
      }
    })()
    return () => {
      mounted = false
    }
  }, [])

  const health = typeof cc?.health_score === 'number' ? cc.health_score : null
  const hints = Array.isArray(cc?.predictive_hints) ? (cc.predictive_hints as string[]) : []
  const proc = cc?.process as Record<string, unknown> | undefined
  const runs = proc?.omni_workflow_runs as Record<string, unknown> | undefined
  const byStatus = (runs?.by_status as Record<string, number> | undefined) ?? {}
  const totalRuns = typeof runs?.total_in_window === 'number' ? runs.total_in_window : 0
  const completedRuns = byStatus.completed ?? 0
  const failedRuns = byStatus.failed ?? 0
  const successRate = totalRuns > 0 ? Math.round((completedRuns / totalRuns) * 100) : null

  const healthColor =
    health == null ? 'var(--text-tertiary)' : health >= 70 ? 'var(--accent-green)' : health >= 40 ? 'var(--accent-amber)' : 'var(--accent-red)'

  return (
    <AppLayout>
      <div className="page-header !mb-6">
        <div>
          <h1 className="page-title">MarketFlow</h1>
          <p className="page-subtitle">
            Campaigns, audience analytics, and performance signals across your marketing programs.
            {loading ? ' · Loading…' : ''}
          </p>
        </div>
        <div className="flex gap-2 shrink-0">
          <Button variant="ghost">Export</Button>
          <Button variant="primary">+ New campaign</Button>
        </div>
      </div>

      {error ? <p className="text-[12px] text-red-400 mb-4">{error}</p> : null}

      <div className="stats-row grid grid-cols-[repeat(auto-fill,minmax(200px,1fr))] gap-[12px] mb-[20px]">
        <StatCard label="Published reports" value={reports.length === 0 ? '—' : formatThousands(reports.length)} color="violet" />
        <StatCard label="Active workflows (30d)" value={totalRuns === 0 ? '—' : formatThousands(totalRuns)} color="blue" />
        <StatCard
          label="Success rate"
          value={successRate == null ? '—' : `${successRate}%`}
          color="emerald"
        />
        <StatCard label="Signals to action" value={hints.length === 0 ? '—' : formatThousands(hints.length)} color="amber" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-[1.5fr_1fr] gap-[14px] mb-4">
        <Card
          title="Signals & recommendations"
          subtitle="AI-generated hints to focus your marketing programs."
          headerAction={
            <Badge variant="amber">
              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M12 2L14.5 9.5L22 12L14.5 14.5L12 22L9.5 14.5L2 12L9.5 9.5L12 2Z"/></svg>
              AI signal
            </Badge>
          }
          style={{borderLeft: hints.length > 0 ? '2px solid var(--accent-amber)' : undefined}}
        >
          {hints.length === 0 ? (
            <div className="empty-state-ui py-6">
              <div className="empty-state-ui-icon empty-state-icon-wrap">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5"><circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
              </div>
              <p className="empty-state-ui-title">No signals to act on</p>
              <p className="empty-state-ui-desc">Run a few campaigns or workflows and AI hints will appear here.</p>
            </div>
          ) : (
            <div className="space-y-3">
              {hints.map((h, i) => (
                <div key={i} className="hint-item warning" style={{borderBottom: i < hints.length - 1 ? '1px solid var(--border-subtle)' : 'none', paddingBottom: '12px'}}>
                  <div className="hint-icon"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg></div>
                  <div>
                    <div className="hint-sub">{h}</div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card
          title="Workflow health (30d)"
          subtitle="How your automations performed."
          headerAction={
            health != null ? (
              <span style={{display:'flex',alignItems:'center',gap:'6px',fontSize:'12px'}}>
                <span className="inline-block w-[6px] h-[6px] rounded-full" style={{background:healthColor}}/>
                <span style={{color:healthColor,fontWeight:600}}>{health}/100</span>
              </span>
            ) : null
          }
        >
          {Object.keys(byStatus).length === 0 ? (
            <p className="text-[12px] text-txt-muted">No workflow activity in the last 30 days yet.</p>
          ) : (
            <div className="space-y-3">
              {[
                { key: 'completed', label: 'Completed', tone: 'var(--accent-green)' },
                { key: 'running', label: 'Running', tone: 'var(--accent-blue)' },
                { key: 'pending', label: 'Pending', tone: 'var(--accent-amber)' },
                { key: 'failed', label: 'Failed', tone: 'var(--accent-red)' },
              ].map((row) => {
                const value = byStatus[row.key] ?? 0
                const pct = totalRuns > 0 ? (value / totalRuns) * 100 : 0
                return (
                  <div key={row.key}>
                    <div className="flex items-center justify-between mb-1 text-[12px]">
                      <span style={{color:'var(--text-secondary)'}}>{row.label}</span>
                      <span style={{color:row.tone,fontWeight:600,fontFamily:'var(--font-mono)'}}>{value}</span>
                    </div>
                    <div className="progress-track">
                      <div className="progress-fill" style={{width:`${pct}%`,background:row.tone,backgroundImage:'none'}}/>
                    </div>
                  </div>
                )
              })}
              {failedRuns > 0 && (
                <p className="text-[11px] text-txt-muted mt-2">
                  Tip: review failed runs from the <a href="/planning?tab=failed" className="text-[var(--accent-blue)] hover:underline">Planning page</a>.
                </p>
              )}
            </div>
          )}
        </Card>
      </div>

      <Card title="Published reports" headerAction={<Badge variant="purple">{reports.length}</Badge>} noPadding>
        <div className="overflow-x-auto max-h-[400px] overflow-y-auto">
          {reports.length === 0 ? (
            <EmptyState
              title="No reports published yet"
              description="Published analytics reports will appear here when your workspace creates them."
              icon={<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5"><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M7 17V13M12 17V7M17 17V11"/></svg>}
              action={<button type="button" className="btn btn-ghost-of btn-sm-of">+ Create report</button>}
            />
          ) : (
            <table className="tbl w-full border-collapse">
              <thead className="bg-bg-raised sticky top-0">
                <tr>
                  <th>Name</th>
                  <th>Description</th>
                  <th>Updated</th>
                </tr>
              </thead>
              <tbody>
                {reports.map((r) => (
                  <tr key={r.id || r.name}>
                    <td className="font-[500]">{r.name || r.id || '—'}</td>
                    <td className="text-[11px] text-txt-muted">{r.description || '—'}</td>
                    <td className="mono text-[10px]">{r.updated_at ? String(r.updated_at).slice(0, 10) : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </Card>
    </AppLayout>
  )
}
