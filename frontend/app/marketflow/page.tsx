'use client'

import React, { useEffect, useState } from 'react'
import { AppLayout } from '@/components/Layout'
import { StatCard, Card, Badge, Button, EmptyState } from '@/components/UIComponents'
import { apiClient } from '@/services/apiClient'
import { formatCurrencyUsd, formatThousands } from '@/lib/format'

type CampaignPerf = {
  impressions: number
  clicks: number
  conversions: number
  spend: number
  revenue: number
  ctr: number
  roi: number
}

type Campaign = {
  id: string
  name: string
  campaign_type: string
  status: string
  budget: number
  channels: string[]
  performance: CampaignPerf
}

type MarketingMetrics = {
  total_campaigns: number
  active_campaigns: number
  total_budget: number
  total_spend: number
  total_impressions: number
  total_clicks: number
  total_conversions: number
  avg_ctr: number
  blended_roi: number
  status_breakdown: Record<string, number>
}

const STATUS_META: Record<
  string,
  { label: string; variant: 'plain' | 'blue' | 'green' | 'amber' | 'cyan' | 'red' }
> = {
  draft: { label: 'Draft', variant: 'plain' },
  scheduled: { label: 'Scheduled', variant: 'blue' },
  active: { label: 'Active', variant: 'green' },
  paused: { label: 'Paused', variant: 'amber' },
  completed: { label: 'Completed', variant: 'cyan' },
  cancelled: { label: 'Cancelled', variant: 'red' },
}

export default function MarketFlowPage() {
  const [loading, setLoading] = useState(true)
  const [metrics, setMetrics] = useState<MarketingMetrics | null>(null)
  const [campaigns, setCampaigns] = useState<Campaign[]>([])
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let mounted = true
    ;(async () => {
      setLoading(true)
      setError(null)
      try {
        const [m, cs] = await Promise.all([
          apiClient.getMarketingMetrics().catch(() => null),
          apiClient.listCampaigns().catch(() => []),
        ])
        if (!mounted) return
        setMetrics(m && typeof m === 'object' ? (m as MarketingMetrics) : null)
        setCampaigns(Array.isArray(cs) ? (cs as Campaign[]) : [])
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

  return (
    <AppLayout>
      <div className="page-header !mb-6">
        <div>
          <h1 className="page-title">MarketFlow</h1>
          <p className="page-subtitle">
            Member-outreach campaigns — enrollment, care-gap closure, and engagement.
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
        <StatCard
          label="Campaigns"
          value={metrics ? formatThousands(metrics.total_campaigns) : '—'}
          color="violet"
          cardAccent="#a855f7"
        />
        <StatCard
          label="Active campaigns"
          value={metrics ? formatThousands(metrics.active_campaigns) : '—'}
          color="emerald"
          cardAccent="#10b981"
        />
        <StatCard
          label="Total spend"
          value={metrics ? formatCurrencyUsd(metrics.total_spend) : '—'}
          color="amber"
          cardAccent="#f59e0b"
        />
        <StatCard
          label="Impressions"
          value={metrics ? formatThousands(metrics.total_impressions) : '—'}
          color="blue"
          cardAccent="#3b82f6"
        />
        <StatCard
          label="Avg CTR"
          value={metrics ? `${metrics.avg_ctr}%` : '—'}
          color="teal"
          cardAccent="#06b6d4"
        />
        <StatCard
          label="Blended ROI"
          value={metrics ? `${metrics.blended_roi}%` : '—'}
          color={metrics && metrics.blended_roi < 0 ? 'rose' : 'emerald'}
        />
      </div>

      <Card
        title="Campaigns"
        headerAction={<Badge variant="purple">{campaigns.length}</Badge>}
        noPadding
      >
        <div className="overflow-x-auto max-h-[460px] overflow-y-auto">
          {campaigns.length === 0 ? (
            <EmptyState
              title="No campaigns yet"
              description="Create a campaign to start tracking marketing spend, reach, and ROI."
              icon={
                <svg
                  width="20"
                  height="20"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.5"
                >
                  <path d="M3 11l18-5v12L3 14v-3z" />
                  <path d="M11.6 16.8a3 3 0 1 1-5.8-1.6" />
                </svg>
              }
              action={
                <button type="button" className="btn btn-ghost-of btn-sm-of">
                  + New campaign
                </button>
              }
            />
          ) : (
            <table className="tbl w-full border-collapse">
              <thead className="bg-bg-raised sticky top-0">
                <tr>
                  <th>Campaign</th>
                  <th>Type</th>
                  <th>Status</th>
                  <th>Budget</th>
                  <th>Impressions</th>
                  <th>Clicks</th>
                  <th>CTR</th>
                  <th>ROI</th>
                </tr>
              </thead>
              <tbody>
                {campaigns.map((c) => {
                  const meta = STATUS_META[c.status] ?? STATUS_META.draft
                  const p = c.performance
                  return (
                    <tr key={c.id}>
                      <td className="font-[500]">{c.name}</td>
                      <td className="text-[11px] text-txt-muted capitalize">{c.campaign_type}</td>
                      <td>
                        <Badge variant={meta.variant}>{meta.label}</Badge>
                      </td>
                      <td className="mono">{formatCurrencyUsd(c.budget)}</td>
                      <td className="mono text-[12px]">{formatThousands(p.impressions)}</td>
                      <td className="mono text-[12px]">{formatThousands(p.clicks)}</td>
                      <td className="mono text-[12px]">{p.ctr}%</td>
                      <td
                        className="mono text-[12px]"
                        style={{ color: p.roi < 0 ? 'var(--accent-red)' : 'var(--accent-green)' }}
                      >
                        {p.roi}%
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          )}
        </div>
      </Card>
    </AppLayout>
  )
}
