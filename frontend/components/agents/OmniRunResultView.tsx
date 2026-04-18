'use client'

import React, { useMemo, useState } from 'react'

type PlanStep = {
  id?: string
  description?: string
  agent?: string
  tool?: string
  depends_on?: string[]
  secondary_agents?: string[]
}

function isRecord(x: unknown): x is Record<string, unknown> {
  return x !== null && typeof x === 'object' && !Array.isArray(x)
}

/** API returns `plan` as a list of step dicts (`model_dump()` per step), not `{ steps: [...] }`. */
function extractPlanSteps(plan: unknown): PlanStep[] {
  if (Array.isArray(plan)) {
    return plan.filter((x): x is PlanStep => x !== null && typeof x === 'object' && !Array.isArray(x))
  }
  if (isRecord(plan) && Array.isArray(plan.steps)) {
    return plan.steps as PlanStep[]
  }
  return []
}

function messagesLikelyOfflineStub(messages: string[]): boolean {
  return messages.some(
    (m) =>
      typeof m === 'string' &&
      (m.toLowerCase().includes('offline stub') || m.toLowerCase().includes('[offline]')),
  )
}

export function OmniRunResultView({ result }: { result: unknown }) {
  const [rawOpen, setRawOpen] = useState(false)
  const r = useMemo(() => (isRecord(result) ? result : null), [result])

  if (!r) {
    return (
      <pre className="text-[10px] font-mono text-txt-secondary overflow-x-auto p-3 rounded-lg bg-bg-base border border-line max-h-[240px] overflow-y-auto">
        {JSON.stringify(result, null, 2)}
      </pre>
    )
  }

  const steps = extractPlanSteps(r.plan)
  const planResults = isRecord(r.plan_results) ? r.plan_results : null
  const orchestration = isRecord(r.orchestration) ? r.orchestration : null
  const planningMeta = isRecord(r.planning_meta) ? r.planning_meta : null
  const usedStub =
    planningMeta?.used_offline_stub === true || planningMeta?.source === 'offline_stub'
  const messages = Array.isArray(r.messages) ? (r.messages as string[]) : []
  const stubHintFromMessages = !usedStub && messagesLikelyOfflineStub(messages)
  const showStubBanner = usedStub || stubHintFromMessages

  return (
    <div className="space-y-3 text-[12px]">
      <div className="flex flex-wrap gap-2 items-center">
        <span className="text-txt-muted">done</span>
        <span className="font-mono">{String(r.done)}</span>
        {r.pending_interrupt != null && (
          <>
            <span className="text-txt-muted">· pending_interrupt</span>
            <span className="font-mono text-amber-400">{String(r.pending_interrupt)}</span>
          </>
        )}
        {r.interrupt_id != null && String(r.interrupt_id).length > 0 && (
          <>
            <span className="text-txt-muted">· interrupt_id</span>
            <code className="text-[11px] bg-bg-base px-1.5 py-0.5 rounded border border-line break-all">
              {String(r.interrupt_id)}
            </code>
          </>
        )}
        {r.correlation_id != null && (
          <>
            <span className="text-txt-muted">· correlation_id</span>
            <code className="text-[11px] bg-bg-base px-1.5 py-0.5 rounded border border-line break-all max-w-[200px] truncate inline-block align-bottom" title={String(r.correlation_id)}>
              {String(r.correlation_id)}
            </code>
          </>
        )}
        {r.thread_id != null && String(r.thread_id).length > 0 && (
          <>
            <span className="text-txt-muted">· thread_id</span>
            <code className="text-[11px] bg-bg-base px-1.5 py-0.5 rounded border border-line">{String(r.thread_id)}</code>
          </>
        )}
      </div>

      {r.error != null && String(r.error).length > 0 && (
        <div className="rounded-lg border border-red-500/40 bg-red-500/10 px-3 py-2 text-red-200 text-[11.5px] whitespace-pre-wrap break-words">
          {String(r.error)}
        </div>
      )}

      {showStubBanner && (
        <div className="rounded-lg border border-amber-500/35 bg-amber-500/10 px-3 py-2 text-[11px] text-amber-100/95 space-y-1">
          <div className="font-semibold">
            {usedStub
              ? 'Planner used the offline stub (not a full LLM plan)'
              : 'Run output looks like an offline / stub path (check messages below)'}
          </div>
          {planningMeta?.remediation != null && String(planningMeta.remediation).length > 0 && (
            <p className="text-txt-muted leading-snug">{String(planningMeta.remediation)}</p>
          )}
          <p className="text-txt-muted text-[10px]">
            Open <strong>Agents → Overview</strong> and check <strong>Operational OK</strong>, Redis target, and
            remediation commands. Run <code className="text-txt-secondary">alembic upgrade head</code> if the DB
            is missing workflow tables.
          </p>
        </div>
      )}

      {orchestration && (
        <div className="rounded-lg border border-line bg-bg-base/80 p-3 space-y-1">
          <div className="text-[11px] font-semibold text-txt-primary">Orchestration</div>
          {Object.entries(orchestration).map(([k, v]) => (
            <div key={k} className="flex gap-2 text-[11px]">
              <span className="text-txt-muted shrink-0">{k}</span>
              <span className="font-mono text-txt-secondary break-all">{typeof v === 'object' ? JSON.stringify(v) : String(v)}</span>
            </div>
          ))}
        </div>
      )}

      {steps.length > 0 && (
        <div className="rounded-lg border border-line overflow-hidden">
          <div className="bg-bg-raised px-3 py-2 text-[11px] font-semibold text-txt-primary border-b border-line flex flex-wrap items-center gap-x-2 gap-y-1">
            <span>
              Plan DAG ({steps.length} step{steps.length === 1 ? '' : 's'})
            </span>
            {steps.length <= 3 && showStubBanner && (
              <span className="text-amber-400/90 font-normal text-[10px]">
                Short plan — often LLM stub, emit_plan failure, or DB/Redis issues
              </span>
            )}
          </div>
          <ul className="divide-y divide-line max-h-[220px] overflow-y-auto">
            {steps.map((s) => (
              <li key={String(s.id)} className="px-3 py-2 text-[11px] space-y-0.5">
                <div className="flex flex-wrap gap-x-2 gap-y-0.5">
                  <code className="text-cyan-300/90">{s.id}</code>
                  {s.agent && <BadgeChip label={s.agent} />}
                  {s.tool && s.tool !== 'executor' && <BadgeChip label={s.tool} muted />}
                </div>
                <div className="text-txt-secondary">{s.description}</div>
                {Array.isArray(s.depends_on) && s.depends_on.length > 0 && (
                  <div className="text-txt-muted">
                    depends_on: {s.depends_on.join(', ')}
                  </div>
                )}
                {Array.isArray(s.secondary_agents) && s.secondary_agents.length > 0 && (
                  <div className="text-txt-muted">
                    secondary_agents: {s.secondary_agents.join(', ')}
                  </div>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}

      {planResults && Object.keys(planResults).length > 0 && (
        <div className="rounded-lg border border-line overflow-hidden">
          <div className="bg-bg-raised px-3 py-2 text-[11px] font-semibold text-txt-primary border-b border-line">
            Step results
          </div>
          <div className="max-h-[200px] overflow-y-auto p-2 space-y-2">
            {Object.entries(planResults).map(([stepId, val]) => (
              <div key={stepId} className="text-[10px] font-mono border border-line/60 rounded p-2 bg-bg-base">
                <div className="text-cyan-300/80 mb-1">{stepId}</div>
                <pre className="whitespace-pre-wrap break-all text-txt-secondary overflow-x-auto">
                  {typeof val === 'string' ? val : JSON.stringify(val, null, 2)}
                </pre>
              </div>
            ))}
          </div>
        </div>
      )}

      {isRecord(r.results) && Object.keys(r.results).length > 0 && (
        <div className="rounded-lg border border-line p-2">
          <div className="text-[11px] font-semibold text-txt-primary mb-1">Results by agent</div>
          <pre className="text-[10px] font-mono text-txt-secondary whitespace-pre-wrap break-all max-h-[160px] overflow-y-auto">
            {JSON.stringify(r.results, null, 2)}
          </pre>
        </div>
      )}

      {messages.length > 0 && (
        <div className="rounded-lg border border-line overflow-hidden">
          <div className="bg-bg-raised px-3 py-2 text-[11px] font-semibold text-txt-primary border-b border-line">
            Messages ({messages.length})
          </div>
          <ul className="max-h-[160px] overflow-y-auto divide-y divide-line/50">
            {messages.slice(-40).map((line, i) => (
              <li key={i} className="px-3 py-1.5 text-[10px] font-mono text-txt-muted whitespace-pre-wrap break-all">
                {line}
              </li>
            ))}
          </ul>
        </div>
      )}

      <button
        type="button"
        className="text-[11px] text-txt-muted hover:text-txt-primary underline"
        onClick={() => setRawOpen((o) => !o)}
      >
        {rawOpen ? 'Hide' : 'Show'} raw JSON
      </button>
      {rawOpen && (
        <pre className="text-[10px] font-mono text-txt-secondary overflow-x-auto p-3 rounded-lg bg-bg-base border border-line max-h-[280px] overflow-y-auto">
          {JSON.stringify(result, null, 2)}
        </pre>
      )}
    </div>
  )
}

function BadgeChip({ label, muted }: { label: string; muted?: boolean }) {
  return (
    <span
      className={`inline-block px-1.5 py-0 rounded text-[10px] border ${
        muted ? 'border-line text-txt-muted' : 'border-purple-500/40 text-purple-200/90'
      }`}
    >
      {label}
    </span>
  )
}
