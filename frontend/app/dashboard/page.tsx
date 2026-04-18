/**
 * Dashboard Page — Command Center (`/dashboard/kpis` + activity + workflow preview)
 */
'use client'

import React, { useEffect, useState, useMemo } from 'react'
import { AppLayout } from '@/components/Layout'
import { StatCard, Card, Badge, Button, EmptyState } from '@/components/UIComponents'
import { FlowStepper } from '@/components/FlowStepper'
import { useDashboard, useSystemStatus } from '@/hooks'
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
  const { data: systemStatus, loading: sysLoading } = useSystemStatus(false)
  const [wfPreview, setWfPreview] = useState<WfPreview[]>([])
  const d = mergedKpis(kpis)
  const fromApi = kpis !== null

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

  const timelineItems: { title: string; desc: string; time: string; pending: boolean }[] =
    activity.length > 0
      ? activity.map((a: ActivityItem) => ({
          title: a.description || a.action,
          desc: `${a.user_name} · ${a.resource_type}`,
          time: dayjs(a.timestamp).fromNow(),
          pending: /pending|await/i.test(a.description || ''),
        }))
      : []

  const agentRows = useMemo(() => {
    const tm = (kpis?.talent_metrics || {}) as Record<string, number>
    const fm = (kpis?.finance_metrics || {}) as Record<string, number>
    const pass = typeof tm.screening_pass_rate === 'number' ? tm.screening_pass_rate : 0
    const coll = typeof fm.collection_rate === 'number' ? fm.collection_rate / 100 : 0
    return [
      {
        name: 'TalentAgent',
        color: 'var(--amber)',
        tasks: tm.total_candidates ?? 0,
        acc: pass,
        status: (tm.total_candidates ?? 0) > 0 ? 'Active' : 'Idle',
        processing: false,
      },
      {
        name: 'FinanceAgent',
        color: 'var(--emerald)',
        tasks: fm.total_invoices ?? 0,
        acc: coll,
        status: (fm.total_invoices ?? 0) > 0 ? 'Active' : 'Idle',
        processing: false,
      },
      {
        name: 'GrowthAgent',
        color: 'var(--blue)',
        tasks: d.active_workflows,
        acc: d.agent_accuracy,
        status: d.active_workflows > 0 ? 'Active' : 'Idle',
        processing: false,
      },
      {
        name: 'MarketAgent',
        color: 'var(--violet)',
        tasks: activity.filter((x) => /market|campaign|email/i.test(x.description || x.action)).length,
        acc: d.agent_accuracy,
        status: 'Signals',
        processing: false,
      },
      {
        name: 'InsightAgent',
        color: 'var(--teal)',
        tasks: d.ai_tasks_completed,
        acc: d.agent_accuracy,
        status: d.ai_tasks_completed > 0 ? 'Processing' : 'Idle',
        processing: d.ai_tasks_completed > 0,
      },
    ]
  }, [kpis, d, activity])

  const cap = systemStatus?.capability_summary as Record<string, number> | undefined
  const layers = systemStatus?.layers as Record<string, unknown> | undefined
  const llmLayer = layers?.llm_gateway as { resolved_backend?: string } | undefined

  const dp = kpis?.data_plane
  const showDataPlaneBanner = Boolean(dp && dp.overall_signal && dp.overall_signal !== 'high')
  const missingTables = Array.isArray(dp?.missing_tables) ? dp!.missing_tables! : []

  return (
    <AppLayout>
      {showDataPlaneBanner && (
        <div
          className="mb-4 rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-[12px] text-txt-primary"
          role="status"
        >
          <p className="font-semibold mb-1">Data plane not fully ready</p>
          <p className="text-txt-secondary mb-2">
            Signal: <span className="font-mono text-txt-primary">{dp!.overall_signal}</span>
            {missingTables.length > 0 ? (
              <>
                {' '}
                · Missing tables:{' '}
                <span className="font-mono text-amber-200">{missingTables.join(', ')}</span>
              </>
            ) : null}
            . Run Alembic migrations against this environment so Command Center metrics are
            authoritative.
          </p>
          <a
            href={apiClient.getSystemStatusUrl(true)}
            target="_blank"
            rel="noreferrer"
            className="text-[11px] text-amber-200 underline hover:text-amber-100"
          >
            Open system status (deep) — includes omni_schema snapshot
          </a>
        </div>
      )}
      {process.env.NODE_ENV === 'development' && systemStatus && (
        <Card
          title="Developer: agentic stack"
          subtitle="Shown only in development — capability counts and resolved LLM."
          headerAction={
            <a
              href={apiClient.getOpenApiDocsUrl()}
              target="_blank"
              rel="noreferrer"
              className="text-[11px] text-txt-secondary hover:text-txt-primary underline"
            >
              OpenAPI
            </a>
          }
          className="mb-6 border-dashed border-amber-500/30"
        >
          <div className="flex flex-wrap gap-4 text-[12px]">
            {cap && (
              <div className="flex gap-2 flex-wrap">
                {Object.entries(cap).map(([k, v]) => (
                  <span key={k} className="px-2 py-1 rounded bg-bg-base border border-line">
                    <span className="text-txt-muted">{k}: </span>
                    <span className="font-semibold text-txt-primary">{v}</span>
                  </span>
                ))}
              </div>
            )}
            {llmLayer?.resolved_backend != null ? (
              <span className="text-txt-muted">
                LLM:{' '}
                <span className="font-mono text-txt-primary">{llmLayer.resolved_backend}</span>
              </span>
            ) : null}
            {sysLoading && <span className="text-txt-muted">Refreshing…</span>}
          </div>
        </Card>
      )}

      <div className="page-header !mb-6">
        <div className="ph-left">
          <h1 className="page-title">Command Center</h1>
          <p className="page-subtitle">
            Cross-module KPIs and activity for your workspace
            {loading ? ' · Loading…' : ''}
            {!fromApi && !loading ? ' · Sign in or check permissions to load live metrics.' : null}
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
            New Workflow
          </Button>
        </div>
      </div>

      <div className="stats-row grid grid-cols-[repeat(auto-fill,minmax(200px,1fr))] gap-[12px] mb-[20px]">
        <StatCard
          label="Active Workflows"
          value={formatThousands(d.active_workflows)}
          color="blue"
          delta={
            typeof kpis?.delta_active_workflows_pct === 'number' ? kpis.delta_active_workflows_pct : undefined
          }
          deltaLabel="new runs (30d vs prior)"
        />
        <StatCard
          label="AI Tasks Completed"
          value={formatThousands(d.ai_tasks_completed)}
          color="emerald"
          delta={typeof kpis?.delta_ai_tasks_pct === 'number' ? kpis.delta_ai_tasks_pct : undefined}
          deltaLabel="activity (30d vs prior)"
        />
        <StatCard label="Revenue Pipeline" value={formatCurrencyUsd(d.revenue_pipeline)} color="amber" />
        <StatCard label="Agent Accuracy" value={formatAgentAccuracy(d.agent_accuracy)} color="violet" />
        <StatCard
          label="Hours Saved (heuristic)"
          value={formatThousands(d.hours_saved)}
          color="teal"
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
            { id: '3', label: 'CRM / deal' },
            { id: '4', label: 'Invoice / cash' },
            { id: '5', label: 'Recognized revenue', active: true },
          ]}
        />
        <p className="text-[11px] text-txt-muted mt-3">
          KPI deltas above compare the last 30 days to the prior 30 days where noted.
        </p>
      </Card>

      <div className="g2 grid grid-cols-1 lg:grid-cols-2 gap-[14px] mb-[16px]">
        <Card
          title={
            <>
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="var(--blue)" strokeWidth="2">
                <path d="M12 2a3 3 0 0 1 3 3v1h2a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h2V5a3 3 0 0 1 3-3z" />
              </svg>{' '}
              AI Agent Activity
            </>
          }
          headerAction={
            <span className="live-indicator">
              <span className="live-dot"></span> Derived from KPIs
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
                  <th>Volume signal</th>
                  <th>Quality signal</th>
                </tr>
              </thead>
              <tbody>
                {agentRows.map((row) => (
                  <tr key={row.name}>
                    <td>
                      <div className="agent-cell">
                        <div className="agent-dot live" style={{ background: row.color, color: row.color }}></div>
                        {row.name}
                      </div>
                    </td>
                    <td>
                      <Badge variant={row.processing ? 'blue' : row.status === 'Idle' ? 'purple' : 'green'}>
                        {row.status}
                      </Badge>
                    </td>
                    <td className="font-sans tabular-nums text-[12px] text-txt-primary">{formatThousands(row.tasks)}</td>
                    <td className="font-sans tabular-nums text-[12px]" style={{ color: row.color }}>
                      {formatAgentAccuracy(row.acc)}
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
            <Button variant="ghost" size="sm" style={{ fontSize: '11px', padding: '5px 10px' }}>
              View All
            </Button>
          }
        >
          <div className="timeline">
            {timelineItems.length === 0 ? (
              <EmptyState
                icon={
                  <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                    <path d="M12 8v4l3 3" />
                    <circle cx="12" cy="12" r="10" />
                  </svg>
                }
                title="No recent activity yet"
                description="When your team runs workflows and tools, a live timeline will show up here automatically."
              />
            ) : (
              timelineItems.map((item, i) => (
                <div key={i} className={`tl-item ${item.pending ? 'pending' : 'done'}`}>
                  <div className="text-[12.5px] font-[500] text-txt-primary mb-[2px]">{item.title}</div>
                  <div className="text-[11px] text-txt-muted">{item.desc}</div>
                  <div className="text-[10px] text-txt-muted mt-[3px] font-mono">{item.time}</div>
                </div>
              ))
            )}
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
            Recent classic workflows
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
