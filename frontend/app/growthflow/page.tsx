'use client'

import React, { useEffect, useState } from 'react'
import { AppLayout } from '@/components/Layout'
import { StatCard, Card, Badge, Button, EmptyState } from '@/components/UIComponents'
import { InterruptCard, parseInboxRow } from '@/components/growthflow/InterruptCard'
import { apiClient } from '@/services/apiClient'
import { formatAgentAccuracy, formatCurrencyUsd, formatThousands } from '@/lib/format'

export default function GrowthFlowPage() {
  const [loading, setLoading] = useState(true)
  const [kpis, setKpis] = useState<Record<string, unknown> | null>(null)
  const [cc, setCc] = useState<Record<string, unknown> | null>(null)
  const [inbox, setInbox] = useState<{ items?: unknown[] } | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let mounted = true
    ;(async () => {
      setLoading(true)
      setError(null)
      try {
        const [k, command, decisions] = await Promise.all([
          apiClient.getDashboardKpis().catch(() => null),
          apiClient.getExecutiveCommandCenter(30).catch(() => null),
          apiClient.getExecutiveDecisionInbox(40).catch(() => null),
        ])
        if (!mounted) return
        setKpis(k && typeof k === 'object' ? k : null)
        setCc(command && typeof command === 'object' ? command : null)
        setInbox(decisions && typeof decisions === 'object' ? (decisions as { items?: unknown[] }) : null)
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

  const pipeline = typeof kpis?.revenue_pipeline === 'number' ? kpis.revenue_pipeline : 0
  const activeWf = typeof kpis?.active_workflows === 'number' ? kpis.active_workflows : 0
  const tasks = typeof kpis?.ai_tasks_completed === 'number' ? kpis.ai_tasks_completed : 0
  const acc = typeof kpis?.agent_accuracy === 'number' ? kpis.agent_accuracy : 0
  const health = typeof cc?.health_score === 'number' ? cc.health_score : null
  const pendingHitl = typeof cc?.human_interrupts_pending === 'number' ? cc.human_interrupts_pending : null
  const items = Array.isArray(inbox?.items) ? inbox.items : []

  return (
    <AppLayout>
      <div className="page-header !mb-6">
        <div>
          <div className="flex items-center gap-3 mb-1">
            <h1 className="page-title">GrowthFlow</h1>
            {pendingHitl != null && pendingHitl > 0 && (
              <span className="status-badge" style={{ background: 'rgba(239,68,68,0.12)', color: '#ef4444', border: '1px solid rgba(239,68,68,0.2)' }}>
                Needs review
              </span>
            )}
          </div>
          <p className="text-[13px] text-txt-muted">
            Sales pipeline, deal momentum, and decisions waiting on your team.
          </p>
        </div>
        <div className="flex gap-2 shrink-0">
          <Button variant="ghost">Export</Button>
          <Button variant="primary">+ Add lead</Button>
        </div>
      </div>

      {error ? <p className="text-[12px] text-red-400 mb-4">{error}</p> : null}

      <div className="stats-row grid grid-cols-[repeat(auto-fill,minmax(200px,1fr))] gap-[12px] mb-[20px]">
        <StatCard label="Revenue pipeline" value={formatCurrencyUsd(pipeline)} color="emerald" cardAccent="#10b981" />
        <StatCard label="Active workflows" value={formatThousands(activeWf)} color="blue" cardAccent="#3b82f6" />
        <StatCard label="Automated tasks (30d)" value={formatThousands(tasks)} color="amber" cardAccent="#f59e0b" />
        <StatCard label="Agent accuracy" value={formatAgentAccuracy(acc)} color="teal" cardAccent="#06b6d4" />
        <StatCard label="Pipeline health (30d)" value={health != null ? `${health}/100` : '—'} color="violet" cardAccent="#a855f7" />
        <StatCard
          label="Awaiting your review"
          value={pendingHitl != null ? String(pendingHitl) : '—'}
          color={pendingHitl && pendingHitl > 0 ? 'rose' : 'blue'}
        />
      </div>

      <div className="decision-inbox">
        <div className="decision-inbox-header">
          <div className="decision-inbox-title">Decision inbox</div>
          <span className="decision-inbox-count">{items.length || pendingHitl || 0} items</span>
        </div>
        <div className="p-4 max-h-[480px] overflow-y-auto">
          {items.length === 0 ? (
            <EmptyState
              title="Inbox is clear"
              description="When a workflow needs a human decision, it will show up here for review."
            />
          ) : (
            <div>
              {items.map((row, i) => (
                <InterruptCard key={i} interrupt={parseInboxRow(row)} />
              ))}
            </div>
          )}
        </div>
      </div>
    </AppLayout>
  )
}
