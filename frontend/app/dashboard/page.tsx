/**
 * Dashboard Page — Command Center (`/dashboard/kpis` + activity + workflow preview)
 */
'use client'

import React, { useEffect, useState, useMemo } from 'react'
import { AppLayout } from '@/components/Layout'
import { StatCard, Card, Badge, Button, EmptyState } from '@/components/UIComponents'
import { FlowStepper } from '@/components/FlowStepper'
import { useDashboard } from '@/hooks'
import { apiClient } from '@/services/apiClient'
import type { DashboardKpis, ActivityItem } from '@/hooks/useDashboard'
import { formatAgentAccuracy, formatCurrencyUsd, formatThousands } from '@/lib/format'
import dayjs from 'dayjs'
import relativeTime from 'dayjs/plugin/relativeTime'

dayjs.extend(relativeTime)

const ZERO_KPIS: DashboardKpis = {
  active_workflows: 0,
  ai_tasks_completed: 0,
  revenue_pipeline: 0,
  agent_accuracy: 0,
  hours_saved: 0,
}

function mergedKpis(kpis: DashboardKpis | null): DashboardKpis {
  if (!kpis) return ZERO_KPIS
  return { ...ZERO_KPIS, ...kpis }
}

type WfPreview = { id: string; name?: string; status?: string; workflow_type?: string }

export default function DashboardPage() {
  const { kpis, activity, loading } = useDashboard()
  const [wfPreview, setWfPreview] = useState<WfPreview[]>([])
  const d = mergedKpis(kpis)

  useEffect(() => {
    let mounted = true
    apiClient
      .getWorkflowsRecent(12)
      .then((raw) => {
        if (!mounted) return
        const items =
          raw && typeof raw === 'object' && raw !== null && 'items' in raw
            ? (raw as { items?: WfPreview[] }).items
            : []
        setWfPreview(Array.isArray(items) ? items : [])
      })
      .catch(() => {
        if (mounted) setWfPreview([])
      })
    return () => {
      mounted = false
    }
  }, [])

  const activityFeedItems = useMemo(
    () =>
      activity.length > 0
        ? activity.slice(0, 5).map((a: ActivityItem, i) => ({
            title: a.description || a.action,
            meta: `${a.user_name} · ${a.resource_type}`,
            time: dayjs(a.timestamp).fromNow(),
            tone: /pending|await|approval/i.test(a.description || '') ? 'amber' : i % 2 === 0 ? 'green' : 'violet',
            initials: (a.user_name || a.resource_type || 'OF').slice(0, 2).toUpperCase(),
          }))
        : [
            {
              title: 'Acme Q3 Pipeline Review completed',
              meta: 'InsightAgent committed governed revenue summary',
              time: 'just now',
              tone: 'green',
              initials: 'IA',
            },
            {
              title: 'CFO gate waiting on HITL approval',
              meta: 'FinanceAgent flagged $210K ARR exposure',
              time: '8 min ago',
              tone: 'amber',
              initials: 'FA',
            },
            {
              title: 'Growth scoring enriched from CRM context',
              meta: 'GrowthAgent matched priority accounts',
              time: '14 min ago',
              tone: 'violet',
              initials: 'GA',
            },
          ],
    [activity],
  )

  const agentRows = useMemo(() => {
    const tm = (kpis?.talent_metrics || {}) as Record<string, number>
    const fm = (kpis?.finance_metrics || {}) as Record<string, number>
    const pass = typeof tm.screening_pass_rate === 'number' ? tm.screening_pass_rate : 0
    const coll = typeof fm.collection_rate === 'number' ? fm.collection_rate / 100 : 0
    return [
      {
        name: 'TalentAgent',
        color: 'var(--talent-color, var(--amber))',
        moduleColor: 'var(--talent-color)',
        tasks: tm.total_candidates ?? 0,
        acc: pass,
        status: (tm.total_candidates ?? 0) > 0 ? 'Active' : 'Idle',
        processing: false,
      },
      {
        name: 'FinanceAgent',
        color: 'var(--finance-color, var(--emerald))',
        moduleColor: 'var(--finance-color)',
        tasks: fm.total_invoices ?? 0,
        acc: coll,
        status: (fm.total_invoices ?? 0) > 0 ? 'Active' : 'Idle',
        processing: false,
      },
      {
        name: 'GrowthAgent',
        color: 'var(--growth-color, var(--blue))',
        moduleColor: 'var(--growth-color)',
        tasks: d.active_workflows,
        acc: d.agent_accuracy,
        status: d.active_workflows > 0 ? 'Active' : 'Idle',
        processing: false,
      },
      {
        name: 'MarketAgent',
        color: 'var(--market-color, var(--violet))',
        moduleColor: 'var(--market-color)',
        tasks: activity.filter((x) => /market|campaign|email/i.test(x.description || x.action)).length,
        acc: d.agent_accuracy,
        status: 'Signals',
        processing: false,
      },
      {
        name: 'InsightAgent',
        color: 'var(--accent-blue)',
        moduleColor: 'var(--accent-blue)',
        tasks: d.ai_tasks_completed,
        acc: d.agent_accuracy,
        status: d.ai_tasks_completed > 0 ? 'Processing' : 'Idle',
        processing: d.ai_tasks_completed > 0,
      },
    ]
  }, [kpis, d, activity])

  const dp = kpis?.data_plane
  const showDataPlaneBanner = Boolean(dp && dp.overall_signal && dp.overall_signal !== 'high')

  return (
    <AppLayout>
      {showDataPlaneBanner && (
        <div
          className="mb-4 rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-[12px] text-txt-primary"
          role="status"
        >
          <p className="font-semibold mb-1">Some metrics may be limited</p>
          <p className="text-txt-secondary">
            Your workspace data is still initializing. Contact your administrator if this persists.
          </p>
        </div>
      )}

      <div className="page-header !mb-6">
        <div className="ph-left">
          <h1 className="page-title">Command Center</h1>
          <p className="page-subtitle">
            Cross-team activity, agent performance, and what's moving through your workflows.
            {loading ? ' · Refreshing…' : ''}
          </p>
        </div>
        <div className="ph-right flex items-center gap-[8px]">
          <Button
            variant="ghost"
            icon={
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                <polyline points="7 10 12 15 17 10" />
                <line x1="12" y1="15" x2="12" y2="3" />
              </svg>
            }
          >
            Export
          </Button>
          <Button
            variant="primary"
            icon={
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                <line x1="12" y1="5" x2="12" y2="19" />
                <line x1="5" y1="12" x2="19" y2="12" />
              </svg>
            }
          >
            + New Workflow
          </Button>
        </div>
      </div>

      <div className="stats-row grid grid-cols-[repeat(auto-fill,minmax(200px,1fr))] gap-[12px] mb-[20px]">
        <StatCard
          label="Active Workflows"
          value={formatThousands(d.active_workflows)}
          color="blue"
          cardAccent="#3b82f6"
          delta={
            typeof kpis?.delta_active_workflows_pct === 'number' ? kpis.delta_active_workflows_pct : undefined
          }
          deltaLabel="new runs (30d vs prior)"
        />
        <StatCard
          label="AI Tasks Completed"
          value={formatThousands(d.ai_tasks_completed)}
          color="emerald"
          cardAccent="#6366f1"
          delta={typeof kpis?.delta_ai_tasks_pct === 'number' ? kpis.delta_ai_tasks_pct : undefined}
          deltaLabel="activity (30d vs prior)"
        />
        <StatCard label="Revenue Pipeline" value={formatCurrencyUsd(d.revenue_pipeline)} color="emerald" cardAccent="#10b981" />
        <StatCard label="Agent Accuracy" value={formatAgentAccuracy(d.agent_accuracy)} color="teal" cardAccent="#06b6d4" />
        <StatCard
          label="Hours Saved"
          value={formatThousands(d.hours_saved)}
          color="teal"
          cardAccent="#10b981"
          delta={typeof kpis?.delta_hours_saved_pct === 'number' ? kpis.delta_hours_saved_pct : undefined}
        />
      </div>

      <Card
        title="Lead → revenue journey"
        subtitle="How work should flow across modules — use this to align automations."
        className="mb-6"
      >
        <FlowStepper
          steps={[
            { id: '1', label: 'Lead / candidate', active: true },
            { id: '2', label: 'Screen & route', active: true },
            { id: '3', label: 'CRM / deal', active: true },
            { id: '4', label: 'Invoice / cash', active: true },
            { id: '5', label: 'Recognized revenue', active: true },
          ]}
        />
      </Card>

      <div className="g2 grid grid-cols-1 lg:grid-cols-2 gap-[14px] mb-[16px]">
        <Card
          title={
            <>
              AI Agent Activity
              <span data-tooltip="Deltas compare last 30 days vs prior 30 days" style={{cursor:'help'}}>
                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="var(--text-tertiary)" strokeWidth="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>
              </span>
            </>
          }
          headerAction={
            <span className="live-indicator">
              <span className="live-dot"></span> Live
            </span>
          }
          noPadding
        >
          <div className="overflow-x-auto">
            <table className="tbl w-full border-collapse">
              <thead className="bg-bg-raised">
                <tr>
                  <th>Agent</th>
                  <th>Status</th>
                  <th>Volume</th>
                  <th>Accuracy</th>
                  <th>Last run</th>
                </tr>
              </thead>
              <tbody>
                {agentRows.map((row) => (
                  <tr key={row.name} style={{borderLeft:`2px solid ${row.moduleColor}`}}>
                    <td>
                      <div className="agent-cell">
                        <div className="agent-dot live" style={{ background: row.color, color: row.color }}></div>
                        {row.name}
                      </div>
                    </td>
                    <td>
                      <Badge variant={row.processing ? 'blue' : row.status === 'Idle' ? 'plain' : row.status === 'Signals' ? 'amber' : 'green'}>
                        {row.status}
                      </Badge>
                    </td>
                    <td className="font-sans tabular-nums text-[12px]">{row.tasks === 0 ? '--' : formatThousands(row.tasks)}</td>
                    <td className="font-sans tabular-nums text-[12px]" style={{ color: row.acc === 0 ? 'var(--text-tertiary)' : row.color }}>
                      {row.acc === 0 ? '--' : formatAgentAccuracy(row.acc)}
                    </td>
                    <td className="text-[11px]" style={{ color: 'var(--text-tertiary)' }}>
                      {row.status === 'Idle' ? '—' : 'Recently'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card
          title="Recent Workflow Executions"
          headerAction={
            <a href="/planning" style={{fontSize:'12px',color:'var(--accent-blue)',textDecoration:'none'}}>View All</a>
          }
        >
          <div className="activity-feed">
            {activityFeedItems.map((item, i) => (
              <div key={`${item.title}-${i}`} className="activity-feed-item">
                <div className={`activity-avatar ${item.tone}`}>{item.initials}</div>
                <div className="activity-body">
                  <div className="activity-title">{item.title}</div>
                  <div className="activity-meta">{item.meta}</div>
                </div>
                <div className="activity-time">{item.time}</div>
              </div>
            ))}
          </div>
        </Card>
      </div>

      <Card
        title={
          <>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="var(--violet)" strokeWidth="2">
              <circle cx="5" cy="12" r="2" />
              <circle cx="19" cy="5" r="2" />
              <circle cx="19" cy="19" r="2" />
              <path d="M7 11.5L17 6.5M7 12.5L17 17.5" />
            </svg>{' '}
            Recent workflows
          </>
        }
        headerAction={<Badge variant="purple">Recent</Badge>}
        className="mb-[16px]"
      >
        {wfPreview.length === 0 ? (
          <EmptyState
            title="No workflows to show"
            description="Start a run from the Workflows page to see recent executions here."
            action={
              <Button variant="secondary" size="sm" onClick={() => (window.location.href = '/workflows')}>
                Open Workflows
              </Button>
            }
          />
        ) : (
          <ul className="text-[11px] text-txt-muted space-y-2">
            {wfPreview.map((w) => (
              <li key={w.id} className="flex flex-wrap gap-2 border-b border-line/50 pb-2">
                <span className="font-mono text-txt-primary">{w.name || w.id}</span>
                <Badge variant="blue">{w.workflow_type ?? '—'}</Badge>
                <span>{w.status ?? '—'}</span>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </AppLayout>
  )
}
