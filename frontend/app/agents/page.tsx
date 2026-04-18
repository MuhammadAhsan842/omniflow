'use client'

import React, { useState, useMemo, useCallback } from 'react'
import { AppLayout } from '@/components/Layout'
import { Card, Badge, Button, EmptyState } from '@/components/UIComponents'
import { OmniRunResultView } from '@/components/agents/OmniRunResultView'
import { useAgentsConsole } from '@/hooks'
import { useNotification } from '@/hooks/useNotification'
import { apiClient } from '@/services/apiClient'
import {
  parseRoadmapCategories,
  roadmapCategoryToAgentCard,
  categoryImplementationStats,
} from '@/lib/roadmapUi'

function StatusRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-3 py-1 border-b border-line/60 last:border-0">
      <span className="text-txt-muted">{label}</span>
      <span className="text-txt-primary font-mono text-[11px] text-right break-all">{value}</span>
    </div>
  )
}

const DOMAIN_ICONS = ['🎯', '💹', '🚀', '📡', '🔮', '🧩', '⚙️', '📊']

type AgentsTab = 'overview' | 'console' | 'hitl' | 'async' | 'data' | 'tools'

const TAB_LABELS: { id: AgentsTab; label: string }[] = [
  { id: 'overview', label: 'Overview' },
  { id: 'console', label: 'OmniFlow run' },
  { id: 'hitl', label: 'HITL queue' },
  { id: 'async', label: 'Async jobs' },
  { id: 'data', label: 'NL & dataops' },
  { id: 'tools', label: 'Tools' },
]

export default function AgentsPage() {
  const {
    capabilities,
    agentStatus,
    roadmap,
    audit,
    pendingInterrupts,
    loading,
    running,
    refresh,
    runGoal,
  } = useAgentsConsole()
  const { notify } = useNotification()
  const [tab, setTab] = useState<AgentsTab>('overview')
  const [goal, setGoal] = useState('Summarize CRM readiness for this tenant.')
  const [runResult, setRunResult] = useState<unknown>(null)

  const [asyncGoal, setAsyncGoal] = useState('Run a lightweight planner smoke test.')
  const [jobId, setJobId] = useState('')
  const [jobView, setJobView] = useState<unknown>(null)
  const [jobLoading, setJobLoading] = useState(false)

  const [hitlNote, setHitlNote] = useState('')
  const [resolvingId, setResolvingId] = useState<string | null>(null)

  const [nlQuestion, setNlQuestion] = useState('How many workflows ran in the last 7 days?')
  const [nlBusy, setNlBusy] = useState(false)
  const [nlOut, setNlOut] = useState<unknown>(null)

  const [pandasSource, setPandasSource] = useState(
    'import pandas as pd\ndef run(df):\n    return df.head(3)',
  )
  const [pandasRows, setPandasRows] = useState('[{"a":1},{"a":2}]')
  const [pandasBusy, setPandasBusy] = useState(false)
  const [pandasOut, setPandasOut] = useState<unknown>(null)

  const [dvPlan, setDvPlan] = useState('Sum column x')
  const [dvExpr, setDvExpr] = useState('sum(d["x"] for d in data["rows"])')
  const [dvSample, setDvSample] = useState('{"rows": [{"x": 1}, {"x": 2}]}')
  const [dvBusy, setDvBusy] = useState(false)
  const [dvOut, setDvOut] = useState<unknown>(null)

  const [redactText, setRedactText] = useState('Contact: test@example.com')
  const [redactOut, setRedactOut] = useState('')
  const [redactBusy, setRedactBusy] = useState(false)

  const [lgMsg, setLgMsg] = useState('ping')
  const [lgBusy, setLgBusy] = useState(false)
  const [lgOut, setLgOut] = useState<unknown>(null)

  const [lgHitlGoal, setLgHitlGoal] = useState('Draft a one-line summary.')
  const [lgHitlThread, setLgHitlThread] = useState('')
  const [lgHitlStartOut, setLgHitlStartOut] = useState<unknown>(null)
  const [lgResumeThread, setLgResumeThread] = useState('')
  const [lgResumeNote, setLgResumeNote] = useState('')
  const [lgHitlBusy, setLgHitlBusy] = useState(false)

  const [outTenant, setOutTenant] = useState('')
  const [outCorr, setOutCorr] = useState('')
  const [outAgent, setOutAgent] = useState('planner')
  const [outCorrect, setOutCorrect] = useState(true)
  const [outBusy, setOutBusy] = useState(false)

  const [metricsBusy, setMetricsBusy] = useState(false)
  const [metricsResult, setMetricsResult] = useState<unknown>(null)

  const roadmapCards = useMemo(() => {
    const cats = parseRoadmapCategories(roadmap)
    if (cats.length === 0) return []
    return cats.map((cat, i) => {
      const card = roadmapCategoryToAgentCard(cat, i)
      const st = categoryImplementationStats(cat)
      return { ...card, st, icon: DOMAIN_ICONS[i % DOMAIN_ICONS.length], idx: i }
    })
  }, [roadmap])

  const handleRun = async () => {
    setRunResult(null)
    try {
      const r = await runGoal(goal)
      setRunResult(r)
    } catch {
      /* notified in hook */
    }
  }

  const pollJob = useCallback(async () => {
    const id = jobId.trim()
    if (!id) {
      notify('Job', 'Enter a job_id', 'error')
      return
    }
    setJobLoading(true)
    try {
      const j = await apiClient.getAgentJob(id)
      setJobView(j)
    } catch (e: unknown) {
      setJobView(null)
      const msg = e && typeof e === 'object' && 'message' in e ? String((e as Error).message) : 'Job fetch failed'
      notify('Job', msg, 'error')
    } finally {
      setJobLoading(false)
    }
  }, [jobId, notify])

  const enqueueAsync = async () => {
    setJobView(null)
    try {
      const r = await apiClient.omniflowRunAsync(asyncGoal.trim(), undefined)
      if (r && typeof r === 'object' && 'job_id' in r) {
        setJobId(String((r as { job_id: string }).job_id))
        notify('Async', 'Job queued', 'info')
      }
    } catch (e: unknown) {
      const msg = e && typeof e === 'object' && 'message' in e ? String((e as Error).message) : 'Enqueue failed'
      notify('Async', msg, 'error')
    }
  }

  const resolveInterrupt = async (interruptId: string, approved: boolean) => {
    setResolvingId(interruptId)
    try {
      await apiClient.resolveAgentsInterrupt(interruptId, { approved, note: hitlNote.trim() || undefined })
      notify('HITL', approved ? 'Approved — run may continue' : 'Rejected', 'info')
      setHitlNote('')
      await refresh()
    } catch (e: unknown) {
      const msg = e && typeof e === 'object' && 'message' in e ? String((e as Error).message) : 'Resolve failed'
      notify('HITL', msg, 'error')
    } finally {
      setResolvingId(null)
    }
  }

  const runNl = async () => {
    setNlBusy(true)
    setNlOut(null)
    try {
      const r = await apiClient.agentsNlQuery(nlQuestion.trim())
      setNlOut(r)
    } catch (e: unknown) {
      const msg = e && typeof e === 'object' && 'message' in e ? String((e as Error).message) : 'NL query failed'
      notify('NL', msg, 'error')
    } finally {
      setNlBusy(false)
    }
  }

  const runPandas = async () => {
    setPandasBusy(true)
    setPandasOut(null)
    try {
      let rows: Record<string, unknown>[] = []
      try {
        const parsed = JSON.parse(pandasRows || '[]')
        rows = Array.isArray(parsed) ? parsed : []
      } catch {
        notify('Pandas', 'Rows must be valid JSON array', 'error')
        setPandasBusy(false)
        return
      }
      const r = await apiClient.agentsPandasSandbox({ transform_source: pandasSource, rows })
      setPandasOut(r)
    } catch (e: unknown) {
      const msg = e && typeof e === 'object' && 'message' in e ? String((e as Error).message) : 'Sandbox failed'
      notify('Pandas', msg, 'error')
    } finally {
      setPandasBusy(false)
    }
  }

  const runSelfVerify = async () => {
    setDvBusy(true)
    setDvOut(null)
    try {
      let sample: Record<string, unknown> = {}
      try {
        const parsed = JSON.parse(dvSample || '{}')
        sample = typeof parsed === 'object' && parsed !== null && !Array.isArray(parsed) ? (parsed as Record<string, unknown>) : { rows: parsed }
      } catch {
        notify('Self-verify', 'Sample JSON invalid', 'error')
        setDvBusy(false)
        return
      }
      const r = await apiClient.runDataOpsSelfVerify({
        plan_text: dvPlan,
        python_expr: dvExpr,
        sample_data: sample,
      })
      setDvOut(r)
    } catch (e: unknown) {
      const msg = e && typeof e === 'object' && 'message' in e ? String((e as Error).message) : 'Self-verify failed'
      notify('Self-verify', msg, 'error')
    } finally {
      setDvBusy(false)
    }
  }

  const runRedact = async () => {
    setRedactBusy(true)
    try {
      const r = await apiClient.agentsRedact(redactText)
      setRedactOut(typeof r === 'object' && r !== null && 'redacted' in r ? String((r as { redacted: string }).redacted) : '')
    } catch (e: unknown) {
      const msg = e && typeof e === 'object' && 'message' in e ? String((e as Error).message) : 'Redact failed'
      notify('Redact', msg, 'error')
    } finally {
      setRedactBusy(false)
    }
  }

  const runLgDemo = async () => {
    setLgBusy(true)
    setLgOut(null)
    try {
      setLgOut(await apiClient.runLangGraphDemo(lgMsg))
    } catch (e: unknown) {
      const msg = e && typeof e === 'object' && 'message' in e ? String((e as Error).message) : 'LangGraph demo failed'
      notify('LangGraph', msg, 'error')
    } finally {
      setLgBusy(false)
    }
  }

  const runLgHitlStart = async () => {
    setLgHitlBusy(true)
    setLgHitlStartOut(null)
    try {
      const r = await apiClient.langgraphHitlStart(lgHitlGoal.trim(), lgHitlThread.trim() || undefined)
      setLgHitlStartOut(r)
      if (r && typeof r === 'object' && 'thread_id' in r && r.thread_id) {
        setLgResumeThread(String(r.thread_id))
      }
    } catch (e: unknown) {
      const msg = e && typeof e === 'object' && 'message' in e ? String((e as Error).message) : 'HITL start failed'
      notify('LangGraph', msg, 'error')
    } finally {
      setLgHitlBusy(false)
    }
  }

  const runLgHitlResume = async (approved: boolean) => {
    const tid = lgResumeThread.trim()
    if (!tid) {
      notify('LangGraph', 'thread_id required', 'error')
      return
    }
    setLgHitlBusy(true)
    try {
      setLgHitlStartOut(await apiClient.langgraphHitlResume(tid, approved, lgResumeNote.trim() || undefined))
    } catch (e: unknown) {
      const msg = e && typeof e === 'object' && 'message' in e ? String((e as Error).message) : 'HITL resume failed'
      notify('LangGraph', msg, 'error')
    } finally {
      setLgHitlBusy(false)
    }
  }

  const runMetricsRefresh = async () => {
    setMetricsBusy(true)
    setMetricsResult(null)
    try {
      const r = await apiClient.agentsMetricsRefresh()
      setMetricsResult(r)
      notify('Metrics', 'Refresh completed', 'info')
    } catch (e: unknown) {
      const msg = e && typeof e === 'object' && 'message' in e ? String((e as Error).message) : 'Metrics refresh failed'
      notify('Metrics', msg, 'error')
    } finally {
      setMetricsBusy(false)
    }
  }

  const runOutcome = async () => {
    if (!outTenant.trim() || !outCorr.trim()) {
      notify('Outcome', 'tenant_id and correlation_id required', 'error')
      return
    }
    setOutBusy(true)
    try {
      await apiClient.agentsIngestOutcome({
        tenant_id: outTenant.trim(),
        correlation_id: outCorr.trim(),
        agent: outAgent.trim() || 'agent',
        correct: outCorrect,
        metadata: {},
      })
      notify('Outcome', 'Recorded', 'info')
    } catch (e: unknown) {
      const msg = e && typeof e === 'object' && 'message' in e ? String((e as Error).message) : 'Outcome ingest failed'
      notify('Outcome', msg, 'error')
    } finally {
      setOutBusy(false)
    }
  }

  const platform = agentStatus?.platform as Record<string, unknown> | undefined

  return (
    <AppLayout>
      <div className="page-header !mb-6">
        <div>
          <h1 className="page-title">AI Agents</h1>
          <p className="page-subtitle !text-[13px]">
            Roadmap, runtime status, Omni runs, HITL, async jobs, and tool helpers.
            {loading ? ' · Loading…' : ''}
          </p>
        </div>
      </div>

      <div className="flex flex-wrap gap-2 mb-4">
        {TAB_LABELS.map((t) => (
          <Button
            key={t.id}
            variant={tab === t.id ? 'primary' : 'ghost'}
            onClick={() => setTab(t.id)}
          >
            {t.label}
          </Button>
        ))}
      </div>

      {tab === 'overview' && (
        <>
          <div className="agents-grid mb-4">
            {roadmapCards.length === 0 ? (
              <div className="col-span-full border border-line rounded-[var(--radius-lg)] bg-bg-surface">
                <EmptyState
                  title={loading ? 'Loading roadmap…' : 'No roadmap data yet'}
                  description={
                    loading
                      ? undefined
                      : 'Check that you are signed in and the API URL is correct. The roadmap loads from your agent service.'
                  }
                />
              </div>
            ) : (
              roadmapCards.map((a) => (
                <div key={`${a.name}-${a.idx}`} className="agent-card ac-insight">
                  <div className="agent-header">
                    <div className="agent-icon-wrap" style={{ background: `${a.color}14` }}>
                      {a.icon}
                    </div>
                    <div className={a.processing ? 'status-badge partial' : 'status-badge live'}>
                      {a.processing ? 'Partial rollout' : 'Live'}
                    </div>
                  </div>
                  <div className="agent-name">{a.name}</div>
                  <div className="agent-desc">{a.desc}</div>
                  <div className="pl-2 text-txt-muted text-[11px] mb-3">{a.tasksLabel}</div>
                  <div className="prog-wrap pl-2">
                    <div className="prog-label-row">
                      <span className="prog-label">Implemented (roadmap)</span>
                      <span className="prog-val">{a.st.pctImplemented}%</span>
                    </div>
                    <div className="progress-track">
                      <div className="progress-fill" style={{ width: `${a.st.pctImplemented}%`, background: a.color }} />
                    </div>
                  </div>
                  <div className="agent-metrics">
                    <div>
                      <div className="ag-metric-label">Done</div>
                      <div className="ag-metric-val" style={{ color: a.color }}>
                        {a.st.implemented}
                      </div>
                    </div>
                    <div>
                      <div className="ag-metric-label">Partial</div>
                      <div className="ag-metric-val text-amber-400">{a.st.partial}</div>
                    </div>
                    <div>
                      <div className="ag-metric-label">Planned</div>
                      <div className="ag-metric-val">{a.st.planned}</div>
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>

          {agentStatus && (
            <Card
              title="Agent stack status"
              subtitle="Resolved models, feature flags, and runtime signals (no secrets)."
              headerAction={<Badge variant="cyan">Live</Badge>}
              className="mb-4"
            >
              <div className="text-[12px] space-y-0">
                <StatusRow label="Resolved LLM" value={String(agentStatus.resolved_llm_backend ?? '—')} />
                <StatusRow label="LLM_MODE" value={String(agentStatus.llm_mode ?? '—')} />
                <StatusRow label="Active model" value={String(agentStatus.active_llm_model ?? '—')} />
                <StatusRow label="OpenAI configured" value={agentStatus.openai_configured ? 'yes' : 'no'} />
                <StatusRow label="OpenAI base / model" value={`${String(agentStatus.openai_base_url ?? '—')} · ${String(agentStatus.openai_chat_model ?? '—')}`} />
                <StatusRow label="Groq configured" value={agentStatus.groq_configured ? 'yes' : 'no'} />
                <StatusRow label="Groq base / model" value={`${String(agentStatus.groq_base_url ?? '—')} · ${String(agentStatus.groq_chat_model ?? '—')}`} />
                <StatusRow label="Anthropic configured" value={agentStatus.anthropic_configured ? 'yes' : 'no'} />
                <StatusRow label="Anthropic base / model" value={`${String(agentStatus.anthropic_base_url ?? '—')} · ${String(agentStatus.anthropic_chat_model ?? '—')}`} />
                <StatusRow label="Ollama fallback" value={String(agentStatus.ollama_fallback_enabled ?? '—')} />
                <StatusRow label="Ollama URL / model" value={`${String(agentStatus.ollama_base_url ?? '—')} · ${String(agentStatus.ollama_model ?? '—')}`} />
                <StatusRow label="agents_auth_disabled" value={String(agentStatus.agents_auth_disabled ?? '—')} />
                <StatusRow label="Job queue enabled" value={String(agentStatus.job_queue_enabled ?? '—')} />
                <StatusRow label="Smart notify" value={String(agentStatus.agents_smart_notify_enabled ?? '—')} />
                <StatusRow label="Omni graph version" value={String(agentStatus.omni_graph_version ?? '—')} />
                <StatusRow label="Orchestration" value={String(agentStatus.orchestration_pipeline ?? '—')} />
                <StatusRow label="Replan passes" value={String(agentStatus.omni_plan_max_passes ?? '—')} />
                <StatusRow label="HITL pause" value={String(agentStatus.omni_hitl_pause_enabled ?? '—')} />
                <StatusRow label="Wait events (Redis flag)" value={String(agentStatus.omni_wait_event_redis_enabled ?? '—')} />
                <StatusRow label="Redis healthy" value={String(agentStatus.redis_healthy ?? '—')} />
                {typeof agentStatus.redis_url_host === 'string' && (
                  <StatusRow label="Redis target (host:port)" value={agentStatus.redis_url_host} />
                )}
                <StatusRow
                  label="Operational OK"
                  value={
                    agentStatus.operational_ok === true
                      ? 'yes'
                      : agentStatus.operational_ok === false
                        ? 'no'
                        : '—'
                  }
                />
                {platform &&
                  Object.entries(platform).map(([k, v]) => (
                    <StatusRow key={k} label={`platform.${k}`} value={typeof v === 'object' ? JSON.stringify(v) : String(v)} />
                  ))}
              </div>
              {Array.isArray(agentStatus.operational_alerts) && agentStatus.operational_alerts.length > 0 && (
                <div className="mt-4 pt-3 border-t border-line space-y-3">
                  <div className="text-[11px] font-semibold text-amber-400">
                    Redis + LLM — action needed for cross-worker waits &amp; full planner
                  </div>
                  {(agentStatus.operational_alerts as Array<Record<string, unknown>>).map((a, i) => (
                    <div
                      key={i}
                      className="rounded-lg border border-amber-500/25 bg-amber-500/5 p-3 text-[11px]"
                    >
                      <div className="font-medium text-txt-primary">{String(a.title ?? a.code ?? 'warning')}</div>
                      <p className="text-txt-muted mt-1 leading-snug">{String(a.detail ?? '')}</p>
                      {Array.isArray(a.remediation_commands) && (a.remediation_commands as string[]).length > 0 && (
                        <ul className="mt-2 font-mono text-[10px] space-y-1.5 text-txt-secondary list-disc pl-4">
                          {(a.remediation_commands as string[]).map((c, j) => (
                            <li key={j} className="break-words">
                              {c}
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  ))}
                </div>
              )}
              {agentStatus.operational_ok === true && (
                <p className="mt-3 text-[11px] text-emerald-500/90 border-t border-line pt-3">
                  Redis ping and LLM resolution look healthy — multi-step plans and distributed wait_event should work.
                </p>
              )}
              {typeof agentStatus.local_dev_dependencies === 'object' &&
                agentStatus.local_dev_dependencies !== null &&
                !Array.isArray(agentStatus.local_dev_dependencies) && (
                <div className="mt-3 pt-3 border-t border-line text-[10px] font-mono text-txt-secondary space-y-1">
                  <div className="font-sans text-[11px] font-semibold text-txt-primary mb-1">
                    Optional local stack (Docker)
                  </div>
                  {Object.entries(agentStatus.local_dev_dependencies as Record<string, string>).map(([k, v]) => (
                    <div key={k} className="break-words">
                      <span className="text-txt-muted">{k}: </span>
                      {v}
                    </div>
                  ))}
                </div>
              )}
              {typeof agentStatus.infra === 'object' &&
                agentStatus.infra !== null &&
                !Array.isArray(agentStatus.infra) && (
                <div className="mt-3 pt-3 border-t border-line text-[11px] text-txt-secondary space-y-2">
                  <div className="font-semibold text-txt-primary">Infrastructure</div>
                  <p className="leading-snug">{String((agentStatus.infra as Record<string, unknown>).summary ?? '')}</p>
                  {(agentStatus.infra as Record<string, unknown>).dev_stack_auto_start_enabled === true && (
                    <p className="text-amber-400/90 text-[10px]">
                      Dev auto-compose is enabled — last bootstrap:{' '}
                      {JSON.stringify((agentStatus.infra as Record<string, unknown>).dev_stack_bootstrap ?? {})}
                    </p>
                  )}
                </div>
              )}
            </Card>
          )}

          {roadmap != null &&
            typeof roadmap.summary_counts === 'object' &&
            roadmap.summary_counts !== null && (
              <Card
                title="Capability roadmap"
                subtitle="GET /api/v1/agents/roadmap"
                headerAction={<Badge variant="purple">Roadmap</Badge>}
                className="mb-4"
              >
                <div className="flex flex-wrap gap-3 text-[12px]">
                  {Object.entries(roadmap.summary_counts as Record<string, number>).map(([k, v]) => (
                    <div key={k} className="px-3 py-2 rounded-lg bg-bg-base border border-line">
                      <span className="text-txt-muted capitalize">{k}: </span>
                      <span className="font-semibold text-txt-primary">{v}</span>
                    </div>
                  ))}
                </div>
              </Card>
            )}

          <Card
            title="Agent Governance & Safety Controls"
            headerAction={
              <Badge variant="green">
                <span
                  className="inline-block w-[5px] h-[5px] rounded-full bg-emerald-400 mr-1"
                  style={{ background: 'var(--emerald)' }}
                />
                From API
              </Badge>
            }
            noPadding
            className="mb-4"
          >
            <div className="overflow-x-auto">
              <table className="tbl w-full border-collapse">
                <thead className="bg-bg-raised">
                  <tr>
                    <th>Control</th>
                    <th>Level</th>
                    <th>Value / description</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {(() => {
                    const dom = agentStatus?.domain_policy as Record<string, unknown> | undefined
                    const hitl = agentStatus?.omni_hitl_pause_enabled
                    const rows: {
                      name: string
                      lvl: string
                      lvlVariant: 'amber' | 'blue' | 'purple' | 'cyan'
                      desc: string
                      st: string
                    }[] = []
                    if (typeof hitl === 'boolean') {
                      rows.push({
                        name: 'HITL pause (Omni DAG)',
                        lvl: 'runtime',
                        lvlVariant: hitl ? 'amber' : 'blue',
                        desc: String(
                          hitl
                            ? 'Interrupt steps can pause until POST .../interrupts/{id}/resolve'
                            : 'HITL pause disabled',
                        ),
                        st: hitl ? 'Enabled' : 'Off',
                      })
                    }
                    if (dom) {
                      if (dom.auto_approve_max_usd != null) {
                        rows.push({
                          name: 'Auto-approve ceiling',
                          lvl: 'finance',
                          lvlVariant: 'amber',
                          desc: `USD ${String(dom.auto_approve_max_usd)} — autonomous agent spend cap`,
                          st: 'Configured',
                        })
                      }
                      if (dom.high_risk_score != null) {
                        rows.push({
                          name: 'High-risk score threshold',
                          lvl: 'policy',
                          lvlVariant: 'purple',
                          desc: String(dom.high_risk_score),
                          st: 'Configured',
                        })
                      }
                      if (dom.guardrails != null) {
                        rows.push({
                          name: 'Guardrails summary',
                          lvl: 'domain',
                          lvlVariant: 'cyan',
                          desc: String(dom.guardrails),
                          st: 'Active',
                        })
                      }
                    }
                    if (rows.length === 0) {
                      return (
                        <tr>
                          <td colSpan={4} className="text-center text-[12px] text-txt-muted py-6">
                            Load agent status to see domain policy rows.
                          </td>
                        </tr>
                      )
                    }
                    return rows.map((r) => (
                      <tr key={r.name}>
                        <td>{r.name}</td>
                        <td>
                          <Badge variant={r.lvlVariant}>{r.lvl}</Badge>
                        </td>
                        <td className="text-[11.5px] text-txt-muted">{r.desc}</td>
                        <td>
                          <Badge variant="green">{r.st}</Badge>
                        </td>
                      </tr>
                    ))
                  })()}
                </tbody>
              </table>
            </div>
          </Card>

          <Card title="Pending HITL (snapshot)" subtitle="GET /api/v1/agents/interrupts/pending" className="mb-4">
            {pendingInterrupts.length === 0 ? (
              <p className="text-[12px] text-txt-muted px-1 py-2">No pending interrupts. Open the HITL queue tab to resolve.</p>
            ) : (
              <ul className="text-[11px] font-mono space-y-1 text-txt-secondary">
                {pendingInterrupts.slice(0, 5).map((p) => (
                  <li key={p.id}>
                    {p.id} · {p.goal?.slice(0, 80)}
                    {p.goal && p.goal.length > 80 ? '…' : ''}
                  </li>
                ))}
                {pendingInterrupts.length > 5 && (
                  <li className="text-txt-muted">+{pendingInterrupts.length - 5} more — see HITL queue tab</li>
                )}
              </ul>
            )}
          </Card>

          <Card title="Audit trail (API)" subtitle="GET /api/v1/agents/audit" headerAction={<Badge variant="blue">agents:audit:view</Badge>} noPadding className="mb-4">
            <div className="overflow-x-auto max-h-[320px] overflow-y-auto">
              {audit.length === 0 ? (
                <div className="p-6 text-[12px] text-txt-muted text-center">No audit entries yet.</div>
              ) : (
                <table className="tbl w-full border-collapse">
                  <thead className="bg-bg-raised sticky top-0">
                    <tr>
                      <th>Entry</th>
                    </tr>
                  </thead>
                  <tbody>
                    {audit.map((row, i) => (
                      <tr key={i}>
                        <td className="font-mono text-[10px] whitespace-pre-wrap break-all">
                          {JSON.stringify(row)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </Card>

          <Card
            title="Engineering map (roadmap)"
            subtitle="GET /api/v1/agents/roadmap — engineering_notes"
            className="mt-4"
          >
            <p className="text-[11px] text-txt-muted leading-relaxed font-mono whitespace-pre-wrap break-words">
              {roadmap && typeof roadmap === 'object' && roadmap !== null && 'engineering_notes' in roadmap
                ? String((roadmap as { engineering_notes?: string }).engineering_notes || '—')
                : loading
                  ? 'Loading…'
                  : 'No roadmap notes available.'}
            </p>
          </Card>
        </>
      )}

      {tab === 'console' && (
        <Card
          title="OmniFlow console"
          subtitle="POST /api/v1/agents/run — structured plan / HITL below"
          headerAction={<Badge variant="purple">agents:graph:run</Badge>}
          className="mb-4"
        >
          <div className="space-y-3">
            <textarea
              className="w-full min-h-[88px] rounded-lg border border-line bg-bg-base px-3 py-2 text-[12.5px] text-txt-primary placeholder:text-txt-muted focus:border-line-bright focus:outline-none"
              value={goal}
              onChange={(e) => setGoal(e.target.value)}
              placeholder="Describe a goal for the master planner…"
            />
            <div className="flex flex-wrap gap-2">
              <Button variant="primary" disabled={running} onClick={handleRun}>
                {running ? 'Running…' : 'Run OmniFlow'}
              </Button>
              <Button variant="ghost" disabled={loading} onClick={() => refresh()}>
                Refresh console data
              </Button>
            </div>
            {capabilities && (
              <div>
                <div className="text-[11px] text-txt-muted mb-1">GET /agents/crm/capabilities</div>
                <pre className="text-[10px] font-mono text-txt-secondary overflow-x-auto p-3 rounded-lg bg-bg-base border border-line max-h-[180px] overflow-y-auto">
                  {JSON.stringify(capabilities, null, 2)}
                </pre>
              </div>
            )}
            {runResult != null && (
              <div>
                <div className="text-[11px] text-txt-muted mb-2">Run result</div>
                <OmniRunResultView result={runResult} />
              </div>
            )}
          </div>
        </Card>
      )}

      {tab === 'hitl' && (
        <Card
          title="Human-in-the-loop queue"
          subtitle="GET /agents/interrupts/pending · POST /agents/interrupts/{id}/resolve"
          headerAction={<Badge variant="amber">HITL</Badge>}
          className="mb-4"
        >
          <div className="space-y-3">
            <div className="flex flex-wrap gap-2">
              <Button variant="ghost" disabled={loading} onClick={() => refresh()}>
                Refresh queue
              </Button>
            </div>
            <input
              className="w-full rounded-lg border border-line bg-bg-base px-3 py-2 text-[12px] text-txt-primary"
              placeholder="Optional note for approve/reject"
              value={hitlNote}
              onChange={(e) => setHitlNote(e.target.value)}
            />
            {pendingInterrupts.length === 0 ? (
              <p className="text-[12px] text-txt-muted">No pending interrupts for this tenant.</p>
            ) : (
              <div className="overflow-x-auto border border-line rounded-lg">
                <table className="tbl w-full border-collapse text-[11px]">
                  <thead className="bg-bg-raised">
                    <tr>
                      <th>id</th>
                      <th>goal</th>
                      <th>thread</th>
                      <th>step</th>
                      <th>created</th>
                      <th />
                    </tr>
                  </thead>
                  <tbody>
                    {pendingInterrupts.map((p) => (
                      <tr key={p.id}>
                        <td className="font-mono break-all max-w-[120px]">{p.id}</td>
                        <td className="max-w-[200px] break-words">{p.goal}</td>
                        <td className="font-mono text-[10px] break-all">{p.thread_id ?? '—'}</td>
                        <td className="font-mono">{p.interrupt_step_id ?? '—'}</td>
                        <td className="text-txt-muted whitespace-nowrap">{p.created_at ?? '—'}</td>
                        <td className="whitespace-nowrap">
                          <Button
                            variant="primary"
                            className="mr-1"
                            disabled={resolvingId === p.id}
                            onClick={() => resolveInterrupt(p.id, true)}
                          >
                            Approve
                          </Button>
                          <Button variant="ghost" disabled={resolvingId === p.id} onClick={() => resolveInterrupt(p.id, false)}>
                            Reject
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </Card>
      )}

      {tab === 'async' && (
        <Card
          title="Async OmniFlow jobs"
          subtitle="POST /agents/run/async · GET /agents/jobs/{job_id}"
          headerAction={<Badge variant="cyan">Queue</Badge>}
          className="mb-4"
        >
          <div className="space-y-3">
            <textarea
              className="w-full min-h-[72px] rounded-lg border border-line bg-bg-base px-3 py-2 text-[12px]"
              value={asyncGoal}
              onChange={(e) => setAsyncGoal(e.target.value)}
            />
            <div className="flex flex-wrap gap-2">
              <Button variant="primary" onClick={enqueueAsync}>
                Enqueue run
              </Button>
            </div>
            <div className="flex flex-wrap gap-2 items-center">
              <input
                className="flex-1 min-w-[200px] rounded-lg border border-line bg-bg-base px-3 py-2 text-[12px] font-mono"
                placeholder="job_id"
                value={jobId}
                onChange={(e) => setJobId(e.target.value)}
              />
              <Button variant="ghost" disabled={jobLoading} onClick={pollJob}>
                {jobLoading ? 'Loading…' : 'Poll job'}
              </Button>
            </div>
            {jobView != null && (
              <pre className="text-[10px] font-mono p-3 rounded-lg bg-bg-base border border-line max-h-[320px] overflow-auto">
                {JSON.stringify(jobView, null, 2)}
              </pre>
            )}
          </div>
        </Card>
      )}

      {tab === 'data' && (
        <div className="space-y-4">
          <Card title="NL structured query" subtitle="POST /api/v1/agents/query/nl (allowlisted)" headerAction={<Badge variant="purple">NL</Badge>}>
            <textarea
              className="w-full min-h-[72px] rounded-lg border border-line bg-bg-base px-3 py-2 text-[12px] mb-2"
              value={nlQuestion}
              onChange={(e) => setNlQuestion(e.target.value)}
            />
            <Button variant="primary" disabled={nlBusy} onClick={runNl}>
              {nlBusy ? 'Running…' : 'Execute NL query'}
            </Button>
            {nlOut != null && (
              <pre className="text-[10px] font-mono mt-3 p-3 rounded-lg bg-bg-base border border-line max-h-[280px] overflow-auto">
                {JSON.stringify(nlOut, null, 2)}
              </pre>
            )}
          </Card>

          <Card title="DataOps self-verify" subtitle="POST /api/v1/agents/dataops/self-verify">
            <input
              className="w-full rounded-lg border border-line bg-bg-base px-3 py-2 text-[12px] mb-2"
              value={dvPlan}
              onChange={(e) => setDvPlan(e.target.value)}
              placeholder="plan_text"
            />
            <input
              className="w-full rounded-lg border border-line bg-bg-base px-3 py-2 text-[12px] mb-2 font-mono"
              value={dvExpr}
              onChange={(e) => setDvExpr(e.target.value)}
              placeholder="python_expr"
            />
            <textarea
              className="w-full min-h-[80px] rounded-lg border border-line bg-bg-base px-3 py-2 text-[11px] font-mono mb-2"
              value={dvSample}
              onChange={(e) => setDvSample(e.target.value)}
              placeholder='JSON object bound as `data` in python_expr, e.g. {"rows":[{"x":1}]}'
            />
            <Button variant="primary" disabled={dvBusy} onClick={runSelfVerify}>
              {dvBusy ? 'Running…' : 'Run self-verify'}
            </Button>
            {dvOut != null && (
              <pre className="text-[10px] font-mono mt-3 p-3 rounded-lg bg-bg-base border border-line max-h-[240px] overflow-auto">
                {JSON.stringify(dvOut, null, 2)}
              </pre>
            )}
          </Card>

          <Card title="Pandas sandbox" subtitle="POST /api/v1/agents/dataops/pandas-sandbox">
            <textarea
              className="w-full min-h-[120px] rounded-lg border border-line bg-bg-base px-3 py-2 text-[11px] font-mono mb-2"
              value={pandasSource}
              onChange={(e) => setPandasSource(e.target.value)}
            />
            <textarea
              className="w-full min-h-[64px] rounded-lg border border-line bg-bg-base px-3 py-2 text-[11px] font-mono mb-2"
              value={pandasRows}
              onChange={(e) => setPandasRows(e.target.value)}
              placeholder="JSON array of row objects"
            />
            <Button variant="primary" disabled={pandasBusy} onClick={runPandas}>
              {pandasBusy ? 'Running…' : 'Run sandbox'}
            </Button>
            {pandasOut != null && (
              <pre className="text-[10px] font-mono mt-3 p-3 rounded-lg bg-bg-base border border-line max-h-[280px] overflow-auto">
                {JSON.stringify(pandasOut, null, 2)}
              </pre>
            )}
          </Card>
        </div>
      )}

      {tab === 'tools' && (
        <div className="space-y-4">
          <Card title="PII redaction" subtitle="POST /api/v1/agents/redact · agents:audit:view">
            <textarea
              className="w-full min-h-[64px] rounded-lg border border-line bg-bg-base px-3 py-2 text-[12px] mb-2"
              value={redactText}
              onChange={(e) => setRedactText(e.target.value)}
            />
            <Button variant="primary" disabled={redactBusy} onClick={runRedact}>
              {redactBusy ? '…' : 'Redact'}
            </Button>
            {redactOut && (
              <pre className="text-[11px] font-mono mt-2 p-2 rounded-lg bg-bg-base border border-line whitespace-pre-wrap break-words">
                {redactOut}
              </pre>
            )}
          </Card>

          <Card title="LangGraph demo" subtitle="POST /api/v1/agents/langgraph/run-demo">
            <input
              className="w-full rounded-lg border border-line bg-bg-base px-3 py-2 text-[12px] mb-2"
              value={lgMsg}
              onChange={(e) => setLgMsg(e.target.value)}
            />
            <Button variant="primary" disabled={lgBusy} onClick={runLgDemo}>
              {lgBusy ? '…' : 'Run demo'}
            </Button>
            {lgOut != null && (
              <pre className="text-[10px] font-mono mt-2 p-3 rounded-lg bg-bg-base border border-line max-h-[200px] overflow-auto">
                {JSON.stringify(lgOut, null, 2)}
              </pre>
            )}
          </Card>

          <Card title="LangGraph HITL" subtitle="POST .../hitl/start | .../hitl/resume">
            <div className="space-y-2 text-[12px]">
              <textarea
                className="w-full min-h-[56px] rounded-lg border border-line bg-bg-base px-3 py-2"
                value={lgHitlGoal}
                onChange={(e) => setLgHitlGoal(e.target.value)}
                placeholder="goal"
              />
              <input
                className="w-full rounded-lg border border-line bg-bg-base px-3 py-2 font-mono text-[11px]"
                value={lgHitlThread}
                onChange={(e) => setLgHitlThread(e.target.value)}
                placeholder="optional thread_id"
              />
              <Button variant="primary" disabled={lgHitlBusy} onClick={runLgHitlStart}>
                Start HITL
              </Button>
              {lgHitlStartOut != null && (
                <pre className="text-[10px] font-mono p-2 rounded-lg bg-bg-base border border-line max-h-[160px] overflow-auto">
                  {JSON.stringify(lgHitlStartOut, null, 2)}
                </pre>
              )}
              <div className="pt-2 border-t border-line">
                <input
                  className="w-full rounded-lg border border-line bg-bg-base px-3 py-2 font-mono text-[11px] mb-2"
                  value={lgResumeThread}
                  onChange={(e) => setLgResumeThread(e.target.value)}
                  placeholder="thread_id for resume"
                />
                <input
                  className="w-full rounded-lg border border-line bg-bg-base px-3 py-2 text-[11px] mb-2"
                  value={lgResumeNote}
                  onChange={(e) => setLgResumeNote(e.target.value)}
                  placeholder="optional note"
                />
                <div className="flex gap-2">
                  <Button variant="primary" disabled={lgHitlBusy} onClick={() => runLgHitlResume(true)}>
                    Resume approve
                  </Button>
                  <Button variant="ghost" disabled={lgHitlBusy} onClick={() => runLgHitlResume(false)}>
                    Resume reject
                  </Button>
                </div>
              </div>
            </div>
          </Card>

          <Card title="Metrics refresh" subtitle="POST /api/v1/agents/metrics/refresh · agents:metrics:refresh">
            <Button variant="primary" disabled={metricsBusy} onClick={runMetricsRefresh}>
              {metricsBusy ? '…' : 'Recompute thresholds'}
            </Button>
            {metricsResult != null && (
              <pre className="text-[10px] font-mono mt-3 p-3 rounded-lg bg-bg-base border border-line max-h-[240px] overflow-auto">
                {JSON.stringify(metricsResult, null, 2)}
              </pre>
            )}
          </Card>

          <Card title="Outcome ingest (JWT)" subtitle="POST /api/v1/agents/outcomes · agents:webhook:ingest">
            <div className="grid gap-2 text-[12px]">
              <input className="rounded-lg border border-line bg-bg-base px-3 py-2 font-mono" placeholder="tenant_id" value={outTenant} onChange={(e) => setOutTenant(e.target.value)} />
              <input className="rounded-lg border border-line bg-bg-base px-3 py-2 font-mono" placeholder="correlation_id" value={outCorr} onChange={(e) => setOutCorr(e.target.value)} />
              <input className="rounded-lg border border-line bg-bg-base px-3 py-2" placeholder="agent name" value={outAgent} onChange={(e) => setOutAgent(e.target.value)} />
              <label className="flex items-center gap-2 text-txt-muted">
                <input type="checkbox" checked={outCorrect} onChange={(e) => setOutCorrect(e.target.checked)} />
                correct
              </label>
              <Button variant="primary" disabled={outBusy} onClick={runOutcome}>
                {outBusy ? '…' : 'POST outcome'}
              </Button>
            </div>
          </Card>
        </div>
      )}
    </AppLayout>
  )
}
