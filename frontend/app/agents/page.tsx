'use client'

import React, { useState, useMemo, useCallback } from 'react'
import { AppLayout } from '@/components/Layout'
import { Card, Badge, Button, EmptyState, StatCard } from '@/components/UIComponents'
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
  const codeLike =
    value.includes('://') ||
    value.includes('_') ||
    value.includes('.') ||
    value.includes(':') ||
    value.includes('gpt') ||
    value.includes('true') ||
    value.includes('false')

  return (
    <div className="property-row">
      <span className="property-label">{label}</span>
      <span className={codeLike ? 'property-value code-tag' : 'property-value'}>{value}</span>
    </div>
  )
}

type Tone = 'green' | 'amber' | 'blue' | 'purple' | 'cyan' | 'plain'

function toRecord(value: unknown): Record<string, unknown> {
  if (typeof value === 'string') {
    try {
      const parsed = JSON.parse(value)
      return parsed && typeof parsed === 'object' && !Array.isArray(parsed) ? parsed as Record<string, unknown> : { content: value }
    } catch {
      return { content: value }
    }
  }
  return value && typeof value === 'object' && !Array.isArray(value) ? value as Record<string, unknown> : { content: String(value ?? '') }
}

function pickText(obj: Record<string, unknown>, keys: string[], fallback = '—') {
  for (const key of keys) {
    const value = obj[key]
    if (typeof value === 'string' && value.trim()) return value
    if (typeof value === 'number' || typeof value === 'boolean') return String(value)
  }
  return fallback
}

function parseAuditEntry(row: unknown) {
  const obj = toRecord(row)
  const nested = toRecord(obj.payload ?? obj.event ?? obj.data ?? obj)
  const source = { ...obj, ...nested }
  const ts = pickText(source, ['ts', 'timestamp', 'created_at', 'time'], '')
  return {
    ts,
    agent: pickText(source, ['agent', 'agent_name', 'actor', 'module'], 'OmniFlow'),
    action: pickText(source, ['action', 'event', 'type', 'name'], 'Runtime event'),
    thought: pickText(source, ['thought', 'reasoning', 'internal_logic', 'rationale'], ''),
    content: pickText(source, ['content', 'message', 'summary', 'detail', 'description'], ''),
    correlation: pickText(source, ['correlation_id', 'thread_id', 'run_id', 'id'], ''),
  }
}

function LevelCapsule({ value, tone }: { value: string; tone: Tone }) {
  return <span className={`level-capsule ${tone}`}>{value}</span>
}

function GovernanceStatus({ value }: { value: string }) {
  const active = /enabled|active|configured|yes|healthy/i.test(value)
  return (
    <span className="governance-status">
      <span className={active ? 'status-pip active' : 'status-pip'} />
      {value}
    </span>
  )
}

function AuditTimeline({ rows }: { rows: unknown[] }) {
  if (rows.length === 0) {
    return <div className="p-6 text-[12px] text-txt-muted text-center">No audit entries yet.</div>
  }
  return (
    <div className="audit-timeline">
      {rows.slice(0, 20).map((row, i) => {
        const item = parseAuditEntry(row)
        const lowerAgent = item.agent.toLowerCase()
        const icon = lowerAgent.includes('govern') || lowerAgent.includes('system')
          ? 'S'
          : lowerAgent.includes('growth')
            ? 'G'
            : lowerAgent.includes('finance')
              ? 'F'
              : lowerAgent.includes('talent')
                ? 'T'
                : 'A'
        return (
          <article key={i} className={`audit-event-card agent-${lowerAgent.includes('finance') ? 'finance' : lowerAgent.includes('growth') ? 'growth' : lowerAgent.includes('talent') ? 'talent' : lowerAgent.includes('system') ? 'system' : 'insight'}`}>
            <div className="audit-event-dot" />
            <div className="audit-event-topline">
              <span className="agent-badge"><span>{icon}</span>{item.agent}</span>
              {item.ts ? <span className="audit-time">{item.ts}</span> : null}
            </div>
            <h3 className="audit-action">{item.action}</h3>
            {item.content ? <p className="audit-content">{item.content}</p> : null}
            {item.thought ? (
              <aside className="reasoning-bubble">
                <span>Reasoning</span>
                <p>{item.thought}</p>
              </aside>
            ) : null}
          </article>
        )
      })}
    </div>
  )
}

function buildEngineeringCards(notes: string) {
  const clean = notes.trim()
  if (!clean) return []
  return clean
    .split(/\n{2,}|(?=\n[-*]\s+)/)
    .map((chunk) => chunk.replace(/^[-*]\s*/, '').trim())
    // strip any raw API path that may be embedded in the note
    .map((chunk) => chunk.replace(/\/api\/v1\/[^\s,;`)]+/g, '').trim())
    .filter(Boolean)
    .slice(0, 8)
    .map((chunk, i) => {
      const [head, ...rest] = chunk.split(/[:—-]\s+/)
      return {
        title: head?.replace(/^#+\s*/, '').trim() || `Capability ${i + 1}`,
        description: rest.join(' — ').trim() || chunk,
      }
    })
}

function EngineeringMap({ notes, loading }: { notes: string; loading: boolean }) {
  const cards = buildEngineeringCards(notes)
  if (loading) return <p className="text-[12px] text-txt-muted">Loading roadmap…</p>
  if (cards.length === 0) return <p className="text-[12px] text-txt-muted">No roadmap notes available.</p>
  return (
    <div className="engineering-card-grid">
      {cards.map((card, i) => (
        <article key={`${card.title}-${i}`} className="engineering-card">
          <div className="engineering-card-kicker">Capability {String(i + 1).padStart(2, '0')}</div>
          <h3>{card.title}</h3>
          <p>{card.description}</p>
        </article>
      ))}
    </div>
  )
}

function stringifyValue(value: unknown) {
  if (value == null) return '—'
  if (typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean') return String(value)
  if (Array.isArray(value)) return `${value.length} items`
  return 'Object'
}

function rowsFromOutput(value: unknown): Record<string, unknown>[] {
  if (Array.isArray(value)) return value.filter((row): row is Record<string, unknown> => !!row && typeof row === 'object' && !Array.isArray(row))
  if (value && typeof value === 'object' && !Array.isArray(value)) {
    const obj = value as Record<string, unknown>
    const rows = obj.rows ?? obj.result ?? obj.data ?? obj.items
    if (Array.isArray(rows)) return rows.filter((row): row is Record<string, unknown> => !!row && typeof row === 'object' && !Array.isArray(row))
  }
  return []
}

function OutputPreview({ title = 'Result', value }: { title?: string; value: unknown }) {
  const rows = rowsFromOutput(value)
  const obj = value && typeof value === 'object' && !Array.isArray(value) ? value as Record<string, unknown> : null
  const columns = rows.length > 0 ? Array.from(new Set(rows.flatMap((row) => Object.keys(row)))).slice(0, 5) : []

  return (
    <div className="formatted-output">
      <div className="formatted-output-head">
        <span>{title}</span>
        <span>{rows.length > 0 ? `${rows.length} rows` : obj ? 'structured response' : 'text response'}</span>
      </div>
      {rows.length > 0 ? (
        <div className="mini-table-wrap">
          <table className="mini-table">
            <thead>
              <tr>{columns.map((col) => <th key={col}>{col}</th>)}</tr>
            </thead>
            <tbody>
              {rows.slice(0, 6).map((row, i) => (
                <tr key={i}>
                  {columns.map((col) => <td key={col}>{stringifyValue(row[col])}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : obj ? (
        <div className="output-property-grid">
          {Object.entries(obj).slice(0, 8).map(([key, val]) => (
            <div key={key} className="output-property">
              <span>{key}</span>
              <strong>{stringifyValue(val)}</strong>
            </div>
          ))}
        </div>
      ) : (
        <p className="formatted-output-text">{String(value ?? '—')}</p>
      )}
    </div>
  )
}

const DOMAIN_ICONS = ['01', '02', '03', '04', '05', '06', '07', '08']

type AgentsTab = 'overview' | 'console' | 'hitl' | 'async'

const TAB_LABELS: { id: AgentsTab; label: string }[] = [
  { id: 'overview', label: 'Overview' },
  { id: 'console', label: 'Run agent' },
  { id: 'hitl', label: 'Approvals' },
  { id: 'async', label: 'Background jobs' },
]

const DAG_NODES = [
  { id: 's1', icon: 'I', label: 'Insight context', type: 'InsightAgent', status: 'done', detail: 'Frames the goal and retrieves operating memory.' },
  { id: 's2', icon: 'G', label: 'Growth query', type: 'GrowthAgent', status: 'done', detail: 'Queries CRM context and scores pipeline candidates.' },
  { id: 's3', icon: 'F', label: 'Finance review', type: 'FinanceAgent', status: 'done', detail: 'Checks ARR exposure and CFO approval thresholds.' },
  { id: 's4', icon: 'T', label: 'Talent recommend', type: 'TalentAgent', status: 'done', detail: 'Matches AE profile and staffing recommendations.' },
  { id: 's5', icon: 'E', label: 'Executive summary', type: 'InsightAgent', status: 'done', detail: 'Condenses parallel outputs into executive priorities.' },
  { id: 's6', icon: 'B', label: 'Final brief', type: 'LLM', status: 'ready', detail: 'Prepares board-ready output for review.' },
  { id: 's7', icon: 'C', label: 'Commit gate', type: 'Approval', status: 'blocked', detail: 'Requires human approval before committing the patch.' },
]

export default function AgentsPage() {
  const {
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
      notify('Approval', approved ? 'Approved — run may continue' : 'Rejected', 'info')
      setHitlNote('')
      await refresh()
    } catch (e: unknown) {
      const msg = e && typeof e === 'object' && 'message' in e ? String((e as Error).message) : 'Resolve failed'
      notify('Approval', msg, 'error')
    } finally {
      setResolvingId(null)
    }
  }


  return (
    <AppLayout>
      <div className="page-header !mb-6">
        <div>
          <h1 className="page-title">AI Agents</h1>
          <p className="page-subtitle !text-[13px]">
            Monitor agent activity, review pending approvals, and launch new agent runs.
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
          {(() => {
            const counts = (roadmap && typeof roadmap.summary_counts === 'object' ? roadmap.summary_counts : null) as Record<string, number> | null
            const implemented = counts?.implemented ?? roadmapCards.reduce((s, c) => s + c.st.implemented, 0)
            const partial = counts?.partial ?? roadmapCards.reduce((s, c) => s + c.st.partial, 0)
            const planned = counts?.planned ?? roadmapCards.reduce((s, c) => s + c.st.planned, 0)
            const totalCaps = implemented + partial + planned
            const pendingCount = pendingInterrupts.length
            const auditCount = Array.isArray(audit) ? audit.length : 0
            const healthy = agentStatus?.operational_ok === true
            return (
              <div className="stats-row grid grid-cols-[repeat(auto-fill,minmax(200px,1fr))] gap-[12px] mb-[20px]">
                <StatCard
                  label="Active agents"
                  value={roadmapCards.length === 0 ? '—' : String(roadmapCards.length)}
                  color="blue"
                />
                <StatCard
                  label="Pending approvals"
                  value={pendingCount === 0 ? '—' : String(pendingCount)}
                  color={pendingCount > 0 ? 'amber' : 'blue'}
                />
                <StatCard
                  label="Recent decisions"
                  value={auditCount === 0 ? '—' : String(auditCount)}
                  color="violet"
                />
                <StatCard
                  label="System health"
                  value={agentStatus == null ? '—' : healthy ? 'Healthy' : 'Action needed'}
                  color={healthy ? 'emerald' : 'rose'}
                />
                <StatCard
                  label="Capabilities live"
                  value={totalCaps === 0 ? '—' : `${implemented}/${totalCaps}`}
                  color="teal"
                />
              </div>
            )
          })()}

          <div className="section-header">Specialist agents</div>
          <div className="agents-grid mb-6">
            {roadmapCards.length === 0 ? (
              <div className="col-span-full border border-line rounded-[var(--radius-lg)] bg-bg-surface">
                <EmptyState
                  title={loading ? 'Loading agents…' : 'No agents available yet'}
                  description={
                    loading
                      ? undefined
                      : 'Sign in and try again. If this persists, contact your administrator.'
                  }
                />
              </div>
            ) : (
              roadmapCards.map((a) => (
                <div key={`${a.name}-${a.idx}`} className="agent-card ac-insight">
                  <div className="agent-header">
                    <div className="agent-icon-wrap" style={{ background: `${a.color}14`, color: a.color }}>
                      {a.icon}
                    </div>
                    <div className={a.processing ? 'status-badge partial' : 'status-badge live'}>
                      {a.processing ? 'In rollout' : 'Live'}
                    </div>
                  </div>
                  <div className="agent-name">{a.name}</div>
                  <div className="agent-desc">{a.desc}</div>
                  <div className="prog-wrap pl-0 mt-2">
                    <div className="prog-label-row">
                      <span className="prog-label">Capabilities</span>
                      <span className="prog-val">{a.st.pctImplemented}%</span>
                    </div>
                    <div className="progress-track">
                      <div className="progress-fill" style={{ width: `${a.st.pctImplemented}%`, background: a.color }} />
                    </div>
                  </div>
                  <div className="agent-metrics">
                    <div>
                      <div className="ag-metric-label">Live</div>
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

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-[14px] mb-4">
            {agentStatus && (
              <Card
                title="Runtime"
                subtitle="Model, queue, and approval policy."
                headerAction={
                  <span className="live-indicator">
                    <span className="live-dot" />
                    Live
                  </span>
                }
              >
                <div className="property-list">
                  <StatusRow label="AI model" value={String(agentStatus.active_llm_model ?? agentStatus.resolved_llm_backend ?? '—')} />
                  <StatusRow label="Background jobs" value={agentStatus.job_queue_enabled ? 'Enabled' : 'Disabled'} />
                  <StatusRow label="Human approvals" value={agentStatus.omni_hitl_pause_enabled ? 'Required for high-impact actions' : 'Not required'} />
                  <StatusRow
                    label="System health"
                    value={
                      agentStatus.operational_ok === true
                        ? 'All systems healthy'
                        : agentStatus.operational_ok === false
                          ? 'Action needed'
                          : '—'
                    }
                  />
                </div>
                {Array.isArray(agentStatus.operational_alerts) && agentStatus.operational_alerts.length > 0 && (
                  <div className="mt-4 pt-3 border-t border-line space-y-2">
                    {(agentStatus.operational_alerts as Array<Record<string, unknown>>).map((a, i) => (
                      <div
                        key={i}
                        className="rounded-lg border border-amber-500/25 bg-amber-500/5 p-3 text-[11px]"
                      >
                        <div className="font-medium text-txt-primary">{String(a.title ?? a.code ?? 'Attention required')}</div>
                        <p className="text-txt-muted mt-1 leading-snug">{String(a.detail ?? '')}</p>
                      </div>
                    ))}
                  </div>
                )}
              </Card>
            )}

            <Card title="Pending approvals" subtitle="Decisions waiting on a human.">
              {pendingInterrupts.length === 0 ? (
                <div className="empty-state-ui">
                  <div className="empty-state-ui-icon empty-state-icon-wrap" style={{background:'var(--accent-green-lt)',color:'var(--accent-green)'}}>
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><polyline points="20 6 9 17 4 12"/></svg>
                  </div>
                  <p className="empty-state-ui-title">All caught up</p>
                  <p className="empty-state-ui-desc">No approvals waiting on your team right now.</p>
                </div>
              ) : (
                <>
                  <ul className="space-y-2">
                    {pendingInterrupts.slice(0, 4).map((p) => (
                      <li key={p.id} className="flex items-start gap-2.5 p-2.5 rounded-md border border-line/60 bg-bg-base/50">
                        <span className="inline-block w-[6px] h-[6px] rounded-full mt-1.5 flex-shrink-0" style={{background:'var(--accent-amber)'}}/>
                        <div className="flex-1 min-w-0">
                          <div className="text-[12px] text-txt-primary line-clamp-2">{p.goal || 'Awaiting approval'}</div>
                          {p.created_at && (
                            <div className="text-[10.5px] text-txt-muted mt-0.5">{p.created_at}</div>
                          )}
                        </div>
                      </li>
                    ))}
                  </ul>
                  <div className="mt-3">
                    <Button variant="ghost" size="sm" onClick={() => setTab('hitl')}>
                      Review all {pendingInterrupts.length} →
                    </Button>
                  </div>
                </>
              )}
            </Card>
          </div>

          <Card
            title="Governance & safety controls"
            subtitle="Approval rules, spending limits, and risk guardrails for autonomous actions."
            headerAction={
              <Badge variant="green">
                <span
                  className="inline-block w-[5px] h-[5px] rounded-full bg-emerald-400 mr-1"
                  style={{ background: 'var(--emerald)' }}
                />
                Live
              </Badge>
            }
            noPadding
            className="mb-4"
          >
            <div className="governance-list">
              {(() => {
                const dom = agentStatus?.domain_policy as Record<string, unknown> | undefined
                const hitl = agentStatus?.omni_hitl_pause_enabled
                const rows: {
                  name: string
                  lvl: string
                  lvlVariant: Tone
                  desc: string
                  st: string
                  metric?: string
                }[] = []
                if (typeof hitl === 'boolean') {
                  rows.push({
                    name: 'Human-in-the-loop approval',
                    lvl: 'runtime',
                    lvlVariant: hitl ? 'amber' : 'blue',
                    desc: String(
                      hitl
                        ? 'High-impact actions pause for a human decision before proceeding.'
                        : 'Disabled — agents may act without human review.',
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
                      desc: `Autonomous agent spend cap`,
                      st: 'Configured',
                      metric: `$${Number(dom.auto_approve_max_usd).toLocaleString()}`,
                    })
                  }
                  if (dom.high_risk_score != null) {
                    rows.push({
                      name: 'High-risk score threshold',
                      lvl: 'policy',
                      lvlVariant: 'purple',
                      desc: 'Risk classification boundary',
                      st: 'Configured',
                      metric: String(dom.high_risk_score),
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
                  return <div className="p-6 text-center text-[12px] text-txt-muted">Governance settings will appear here once configured.</div>
                }
                return rows.map((r) => (
                  <div key={r.name} className="governance-row">
                    <div style={{flex:1,minWidth:0}}>
                      <div className="governance-name">{r.name}</div>
                      <div className="governance-desc">
                        {r.metric && <span style={{fontWeight:600,color:'var(--text-primary)',marginRight:'6px'}}>{r.metric}</span>}
                        {r.desc}
                      </div>
                    </div>
                    <LevelCapsule value={r.lvl} tone={r.lvlVariant} />
                    <GovernanceStatus value={r.st} />
                  </div>
                ))
              })()}
            </div>
          </Card>

          <Card title="Recent activity" subtitle="Decisions, reasoning, and events from your agents." noPadding className="mb-4">
            <AuditTimeline rows={audit} />
          </Card>

          <Card
            title="Capabilities & roadmap"
            subtitle="What each agent can do today, and what's coming next."
            className="mt-4"
          >
            <EngineeringMap
              loading={loading}
              notes={
                roadmap && typeof roadmap === 'object' && roadmap !== null && 'engineering_notes' in roadmap
                  ? String((roadmap as { engineering_notes?: string }).engineering_notes || '')
                  : ''
              }
            />
          </Card>
        </>
      )}

      {tab === 'console' && (
        <Card
          title="Run an agent"
          subtitle="Describe a goal and the planner will orchestrate the right specialists."
          headerAction={<Badge variant="purple">Planner</Badge>}
          className="mb-4"
        >
          <div className="space-y-3">
            <div className="ai-command-wrap">
              <svg className="ai-spark" width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2L14.5 9.5L22 12L14.5 14.5L12 22L9.5 14.5L2 12L9.5 9.5L12 2Z"/></svg>
              <textarea
                className="ai-command-input min-h-[88px]"
                value={goal}
                onChange={(e) => setGoal(e.target.value)}
                placeholder="Describe a goal for the master planner…"
              />
            </div>
            <div className="flex flex-wrap gap-2">
              <Button variant="primary" disabled={running} onClick={handleRun}>
                {running ? 'Running…' : 'Run agent'}
              </Button>
              <Button variant="ghost" disabled={loading} onClick={() => refresh()}>
                Refresh
              </Button>
            </div>
            {!runResult && !running && (
              <div className="omni-workflow-shell">
                <div className="omni-canvas-panel">
                  <div className="omni-panel-header">
                    <div>
                      <div className="omni-panel-title">How a run flows</div>
                      <div className="omni-panel-sub">Goal → specialist agents work in parallel → executive brief → human approval if needed.</div>
                    </div>
                    <span className="omni-status-pill blocked">Preview</span>
                  </div>
                  <div className="omni-dag-canvas" aria-label="Run flow preview">
                    {DAG_NODES.map((node, i) => (
                      <React.Fragment key={node.id}>
                        <div className={`omni-dag-node ${node.status} type-${node.type}`}>
                          <div className="omni-node-top">
                            <span className="omni-node-icon">{node.icon}</span>
                          </div>
                          <span className="omni-node-label">{node.label}</span>
                          <span className="omni-node-type">{node.type}</span>
                        </div>
                        {i < DAG_NODES.length - 1 && <span className="omni-dag-edge" aria-hidden />}
                      </React.Fragment>
                    ))}
                  </div>
                </div>
              </div>
            )}
            {running && !runResult && (
              <div className="rounded-[var(--radius-lg)] border border-line bg-bg-base/40 p-6 flex items-center gap-3">
                <span className="inline-block w-[10px] h-[10px] rounded-full" style={{background:'var(--accent-blue)', animation:'of-pulse 1.4s infinite'}}/>
                <div>
                  <div className="text-[13px] font-semibold text-txt-primary">Agents are working on it…</div>
                  <div className="text-[12px] text-txt-muted">Results will appear here when the run completes.</div>
                </div>
              </div>
            )}
            {runResult != null && (
              <div>
                <div className="section-header" style={{marginBottom: '12px'}}>Run result</div>
                <OmniRunResultView result={runResult} />
              </div>
            )}
          </div>
        </Card>
      )}

      {tab === 'hitl' && (
        <Card
          title="Approval queue"
          subtitle="Decisions where agents are waiting on a human."
          headerAction={
            pendingInterrupts.length > 0
              ? <Badge variant="amber">{pendingInterrupts.length} pending</Badge>
              : <Badge variant="green">All clear</Badge>
          }
          className="mb-4"
        >
          <div className="space-y-3">
            <div className="flex flex-wrap gap-2 items-center">
              <input
                className="ai-field flex-1 min-w-[200px]"
                placeholder="Optional note to leave with your decision…"
                value={hitlNote}
                onChange={(e) => setHitlNote(e.target.value)}
              />
              <Button variant="ghost" disabled={loading} onClick={() => refresh()}>
                Refresh
              </Button>
            </div>
            {pendingInterrupts.length === 0 ? (
              <div className="empty-state-ui py-8">
                <div className="empty-state-ui-icon empty-state-icon-wrap" style={{background:'var(--accent-green-lt)',color:'var(--accent-green)'}}>
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><polyline points="20 6 9 17 4 12"/></svg>
                </div>
                <p className="empty-state-ui-title">Nothing waiting on you</p>
                <p className="empty-state-ui-desc">Approvals will appear here when agents need a human decision.</p>
              </div>
            ) : (
              <div className="hitl-inbox">
                {pendingInterrupts.map((p) => {
                  const goal = p.goal || 'Approval requested'
                  return (
                    <article key={p.id} className="hitl-thread-card">
                      <div className="hitl-thread-main">
                        <div className="hitl-avatar">!</div>
                        <div className="min-w-0 flex-1">
                          <div className="hitl-thread-subject">{goal}</div>
                          <div className="hitl-thread-meta">
                            <span>{p.created_at ?? 'Just now'}</span>
                          </div>
                        </div>
                      </div>
                      <div className="hitl-hover-actions">
                        <button
                          type="button"
                          className="btn-approve"
                          disabled={resolvingId === p.id}
                          onClick={() => resolveInterrupt(p.id, true)}
                        >
                          {resolvingId === p.id ? 'Approving…' : 'Approve'}
                        </button>
                        <button
                          type="button"
                          className="btn-reject"
                          disabled={resolvingId === p.id}
                          onClick={() => resolveInterrupt(p.id, false)}
                        >
                          Reject
                        </button>
                      </div>
                    </article>
                  )
                })}
              </div>
            )}
          </div>
        </Card>
      )}

      {tab === 'async' && (
        <div className="grid grid-cols-1 lg:grid-cols-[1.2fr_1fr] gap-[14px] mb-4">
          <Card
            title="Queue a run"
            subtitle="Send a long-running task to a background worker so you can keep using the app."
            headerAction={<Badge variant="cyan">Background</Badge>}
          >
            <div className="space-y-3">
              <div className="ai-command-wrap">
                <svg className="ai-spark" width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2L14.5 9.5L22 12L14.5 14.5L12 22L9.5 14.5L2 12L9.5 9.5L12 2Z"/></svg>
                <textarea
                  className="ai-command-input min-h-[88px]"
                  value={asyncGoal}
                  onChange={(e) => setAsyncGoal(e.target.value)}
                  placeholder="What should the agent work on in the background?"
                />
              </div>
              <Button variant="primary" onClick={enqueueAsync}>
                Queue this run
              </Button>
              {jobId && (
                <div className="rounded-md border border-line bg-bg-base/50 p-3 text-[12px] flex items-center gap-2">
                  <span className="inline-block w-[6px] h-[6px] rounded-full" style={{background:'var(--accent-blue)'}}/>
                  <span className="text-txt-secondary">Latest job queued.</span>
                  <Button variant="ghost" size="sm" disabled={jobLoading} onClick={pollJob}>
                    {jobLoading ? 'Checking…' : 'Check status'}
                  </Button>
                </div>
              )}
            </div>
          </Card>

          <Card title="Job status" subtitle="Latest result for your background runs.">
            {jobView != null ? (
              <OutputPreview title="Status" value={jobView} />
            ) : (
              <div className="empty-state-ui py-6">
                <div className="empty-state-ui-icon empty-state-icon-wrap">
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>
                </div>
                <p className="empty-state-ui-title">No job in progress</p>
                <p className="empty-state-ui-desc">Queue a run on the left and the status will show up here.</p>
              </div>
            )}
          </Card>
        </div>
      )}

    </AppLayout>
  )
}
