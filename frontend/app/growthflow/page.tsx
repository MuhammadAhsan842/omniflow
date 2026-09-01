'use client'

import React, { useEffect, useState } from 'react'
import { AppLayout } from '@/components/Layout'
import { StatCard, Card, Badge, Button, EmptyState } from '@/components/UIComponents'
import { apiClient } from '@/services/apiClient'
import { formatCurrencyUsd, formatThousands } from '@/lib/format'
import { AnalyticsDashboard } from '@/components/analytics/AnalyticsDashboard'

type Opportunity = {
  id: string
  name: string
  company_name: string
  contact_email: string
  stage: string
  amount: number
  probability: number
  source: string
  expected_close_date: string | null
}

type SalesMetrics = {
  open_opportunities: number
  total_pipeline_value: number
  weighted_pipeline_value: number
  won_value: number
  won_count: number
  lost_count: number
  win_rate: number
  avg_deal_size: number
  stage_breakdown: Record<string, number>
}

const STAGE_ORDER = ['lead', 'qualified', 'proposal', 'negotiation', 'won', 'lost'] as const

const STAGE_META: Record<
  string,
  { label: string; variant: 'blue' | 'cyan' | 'amber' | 'purple' | 'green' | 'red'; tone: string }
> = {
  lead: { label: 'Lead', variant: 'blue', tone: '#3b82f6' },
  qualified: { label: 'Qualified', variant: 'cyan', tone: '#06b6d4' },
  proposal: { label: 'Proposal', variant: 'amber', tone: '#f59e0b' },
  negotiation: { label: 'Negotiation', variant: 'purple', tone: '#a855f7' },
  won: { label: 'Won', variant: 'green', tone: '#22c55e' },
  lost: { label: 'Lost', variant: 'red', tone: '#ef4444' },
}

export default function GrowthFlowPage() {
  const [loading, setLoading] = useState(true)
  const [metrics, setMetrics] = useState<SalesMetrics | null>(null)
  const [opportunities, setOpportunities] = useState<Opportunity[]>([])
  const [error, setError] = useState<string | null>(null)
  const [tab, setTab] = useState<'overview' | 'analytics'>('overview')
  const [syncing, setSyncing] = useState(false)
  const [syncResult, setSyncResult] = useState<{ ok: boolean; text: string } | null>(null)

  const handleSyncToTwenty = async () => {
    setSyncing(true)
    setSyncResult(null)
    try {
      const r = (await apiClient.syncSalesToTwenty()) as {
        ok?: boolean
        created?: string[]
        skipped?: string[]
        errors?: unknown[]
        error?: string
      }
      if (r?.ok) {
        const created = Array.isArray(r.created) ? r.created.length : 0
        const skipped = Array.isArray(r.skipped) ? r.skipped.length : 0
        const failed = Array.isArray(r.errors) ? r.errors.length : 0
        setSyncResult({
          ok: failed === 0,
          text:
            `✓ Synced to Twenty CRM — ${created} compan${created === 1 ? 'y' : 'ies'} created, ` +
            `${skipped} already present${failed ? `, ${failed} failed` : ''}.`,
        })
      } else {
        setSyncResult({ ok: false, text: `Sync failed: ${r?.error || 'unknown error'}` })
      }
    } catch (e) {
      setSyncResult({ ok: false, text: e instanceof Error ? `Sync failed: ${e.message}` : 'Sync failed' })
    } finally {
      setSyncing(false)
    }
  }

  useEffect(() => {
    let mounted = true
    ;(async () => {
      setLoading(true)
      setError(null)
      try {
        const [m, opps] = await Promise.all([
          apiClient.getSalesMetrics().catch(() => null),
          apiClient.listOpportunities().catch(() => []),
        ])
        if (!mounted) return
        setMetrics(m && typeof m === 'object' ? (m as SalesMetrics) : null)
        setOpportunities(Array.isArray(opps) ? (opps as Opportunity[]) : [])
      } catch (e) {
        if (mounted) setError(e instanceof Error ? e.message : 'Failed to load GrowthFlow data')
      } finally {
        if (mounted) setLoading(false)
      }
    })()
    return () => {
      mounted = false
    }
  }, [])

  const breakdown = metrics?.stage_breakdown ?? {}
  const maxStage = Math.max(1, ...STAGE_ORDER.map((s) => breakdown[s] ?? 0))

  return (
    <AppLayout>
      <div className="page-header !mb-6">
        <div>
          <h1 className="page-title">GrowthFlow</h1>
          <p className="text-[13px] text-txt-muted">
            Provider-network contracting pipeline — practices being recruited in-network.
            {loading ? ' · Loading…' : ''}
          </p>
        </div>
        <div className="flex gap-2 shrink-0">
          <Button variant="ghost">Export</Button>
          <Button variant="secondary">+ New opportunity</Button>
          <Button variant="primary" disabled={syncing} onClick={handleSyncToTwenty}>
            {syncing ? 'Syncing…' : 'Sync to Twenty CRM'}
          </Button>
        </div>
      </div>

      {syncResult ? (
        <div
          className="mb-4 rounded-[var(--radius-md)] border px-3 py-2 text-[12px]"
          style={
            syncResult.ok
              ? { borderColor: 'rgba(34,197,94,0.3)', background: 'rgba(34,197,94,0.08)', color: 'var(--accent-green)' }
              : { borderColor: 'rgba(239,68,68,0.3)', background: 'rgba(239,68,68,0.08)', color: 'var(--accent-red)' }
          }
        >
          {syncResult.text}
        </div>
      ) : null}

      <div className="tabs">
        <button
          type="button"
          className={tab === 'overview' ? 'tab-btn active' : 'tab-btn'}
          onClick={() => setTab('overview')}
        >
          Pipeline
        </button>
        <button
          type="button"
          className={tab === 'analytics' ? 'tab-btn active' : 'tab-btn'}
          onClick={() => setTab('analytics')}
        >
          Analytics
        </button>
      </div>

      {tab === 'analytics' && (
        <div className="light bg-surface-0 text-fg-primary rounded-[var(--radius-lg)] overflow-hidden border border-line">
          <AnalyticsDashboard />
        </div>
      )}

      {tab === 'overview' && (
        <>
      {error ? <p className="text-[12px] text-red-400 mb-4">{error}</p> : null}

      <div className="stats-row grid grid-cols-[repeat(auto-fill,minmax(200px,1fr))] gap-[12px] mb-[20px]">
        <StatCard
          label="Open opportunities"
          value={metrics ? formatThousands(metrics.open_opportunities) : '—'}
          color="blue"
          cardAccent="#3b82f6"
        />
        <StatCard
          label="Pipeline value"
          value={metrics ? formatCurrencyUsd(metrics.total_pipeline_value) : '—'}
          color="emerald"
          cardAccent="#10b981"
        />
        <StatCard
          label="Weighted pipeline"
          value={metrics ? formatCurrencyUsd(metrics.weighted_pipeline_value) : '—'}
          color="teal"
          cardAccent="#06b6d4"
        />
        <StatCard
          label="Win rate"
          value={metrics ? `${metrics.win_rate}%` : '—'}
          color="violet"
          cardAccent="#a855f7"
        />
        <StatCard
          label="Won value"
          value={metrics ? formatCurrencyUsd(metrics.won_value) : '—'}
          color="amber"
          cardAccent="#f59e0b"
        />
        <StatCard
          label="Avg deal size"
          value={metrics ? formatCurrencyUsd(metrics.avg_deal_size) : '—'}
          color="blue"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-[1fr_1.6fr] gap-[14px]">
        <Card title="Pipeline funnel" subtitle="Opportunities by stage.">
          {opportunities.length === 0 ? (
            <p className="text-[12px] text-txt-muted">No opportunities yet.</p>
          ) : (
            <div className="space-y-3">
              {STAGE_ORDER.map((stage) => {
                const count = breakdown[stage] ?? 0
                const meta = STAGE_META[stage]
                return (
                  <div key={stage}>
                    <div className="flex items-center justify-between mb-1 text-[12px]">
                      <span style={{ color: 'var(--text-secondary)' }}>{meta.label}</span>
                      <span
                        style={{ color: meta.tone, fontWeight: 600, fontFamily: 'var(--font-mono)' }}
                      >
                        {count}
                      </span>
                    </div>
                    <div
                      style={{
                        height: 6,
                        borderRadius: 99,
                        background: 'var(--bg-surface-3)',
                        overflow: 'hidden',
                      }}
                    >
                      <div
                        style={{
                          height: '100%',
                          width: `${Math.max(count ? 6 : 0, (count / maxStage) * 100)}%`,
                          background: meta.tone,
                          borderRadius: 99,
                        }}
                      />
                    </div>
                  </div>
                )
              })}
            </div>
          )}
        </Card>

        <Card
          title="Opportunities"
          headerAction={<Badge variant="blue">{opportunities.length}</Badge>}
          noPadding
        >
          <div className="overflow-x-auto max-h-[440px] overflow-y-auto">
            {opportunities.length === 0 ? (
              <EmptyState
                title="No opportunities yet"
                description="Create an opportunity to start tracking deals through the sales pipeline."
                action={
                  <button type="button" className="btn btn-ghost-of btn-sm-of">
                    + New opportunity
                  </button>
                }
              />
            ) : (
              <table className="tbl w-full border-collapse">
                <thead className="bg-bg-raised sticky top-0">
                  <tr>
                    <th>Opportunity</th>
                    <th>Company</th>
                    <th>Stage</th>
                    <th>Amount</th>
                    <th>Probability</th>
                    <th>Source</th>
                  </tr>
                </thead>
                <tbody>
                  {opportunities.map((o) => {
                    const meta = STAGE_META[o.stage] ?? STAGE_META.lead
                    return (
                      <tr key={o.id}>
                        <td className="font-[500]">{o.name}</td>
                        <td className="text-[12px]">{o.company_name}</td>
                        <td>
                          <Badge variant={meta.variant}>{meta.label}</Badge>
                        </td>
                        <td className="mono">{formatCurrencyUsd(o.amount)}</td>
                        <td className="mono text-[12px]">{Math.round(o.probability)}%</td>
                        <td className="text-[11px] text-txt-muted capitalize">{o.source}</td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            )}
          </div>
        </Card>
      </div>
        </>
      )}
    </AppLayout>
  )
}
