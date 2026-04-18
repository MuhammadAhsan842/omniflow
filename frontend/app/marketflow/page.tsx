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
  const byStatus = runs?.by_status as Record<string, number> | undefined
  const totalRuns = typeof runs?.total_in_window === 'number' ? runs.total_in_window : 0

  return (
    <AppLayout>
      <div className="page-header !mb-6">
        <div>
          <h1 className="page-title">MarketFlow</h1>
          <p className="page-subtitle">
            Analytics definitions, executive health, and process signals.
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
        <StatCard label="Active BI definitions" value={formatThousands(reports.length)} color="violet" />
        <StatCard label="Omni runs (window)" value={formatThousands(totalRuns)} color="blue" />
        <StatCard label="Executive health" value={health != null ? `${health}/100` : '—'} color="emerald" />
        <StatCard label="Predictive hints" value={formatThousands(hints.length)} color="amber" />
      </div>

      {hints.length > 0 ? (
        <Card title="Predictive hints (command center)" className="mb-4">
          <ul className="text-[11px] text-txt-muted list-disc pl-4 space-y-1">
            {hints.map((h, i) => (
              <li key={i}>{h}</li>
            ))}
          </ul>
        </Card>
      ) : null}

      {byStatus && Object.keys(byStatus).length > 0 ? (
        <Card title="Omni workflow runs by status (process intel)" className="mb-4">
          <div className="flex flex-wrap gap-2 text-[11px]">
            {Object.entries(byStatus).map(([k, v]) => (
              <span key={k} className="px-2 py-1 rounded bg-bg-base border border-line">
                <span className="text-txt-muted">{k}: </span>
                <span className="font-mono text-txt-primary">{v}</span>
              </span>
            ))}
          </div>
        </Card>
      ) : null}

      <Card title="BI reports" headerAction={<Badge variant="purple">{reports.length}</Badge>} noPadding>
        <div className="overflow-x-auto max-h-[400px] overflow-y-auto">
          {reports.length === 0 ? (
            <EmptyState
              title="No BI definitions yet"
              description="Published analytics reports will list here when your workspace creates them."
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
