'use client'

import React, { useMemo } from 'react'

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

function extractStepResults(r: Record<string, unknown>): { id: string; agent: string; status: string; output: string; tier?: string }[] {
  const pr = r.plan_results
  if (!isRecord(pr)) return []
  return Object.entries(pr)
    .filter(([, v]) => isRecord(v))
    .map(([id, v]) => {
      const row = v as Record<string, unknown>
      return {
        id,
        agent: String(row.agent || '—'),
        status: String(row.status || '—'),
        output: String(row.output || ''),
        tier: row.verdict_tier != null ? String(row.verdict_tier) : undefined,
      }
    })
}

export function OmniRunResultView({ result }: { result: unknown }) {
  const r = useMemo(() => (isRecord(result) ? result : null), [result])

  if (!r) {
    return (
      <p className="text-[12px] text-txt-muted">No run details to display.</p>
    )
  }

  const steps = extractPlanSteps(r.plan)
  const stepResults = extractStepResults(r)
  const planningMeta = isRecord(r.planning_meta) ? r.planning_meta : null
  const usedStub =
    planningMeta?.used_offline_stub === true || planningMeta?.source === 'offline_stub'
  const messages = Array.isArray(r.messages) ? (r.messages as string[]) : []
  const stubHintFromMessages = !usedStub && messagesLikelyOfflineStub(messages)
  const showStubBanner = usedStub || stubHintFromMessages
  const verdictTier = stepResults.map((s) => s.tier).filter(Boolean)
  const topTier =
    (typeof r.verdict_tier === 'string' && r.verdict_tier) ||
    verdictTier.find((t) => t === 'CRITICAL') ||
    verdictTier.find((t) => t === 'HIGH') ||
    verdictTier[verdictTier.length - 1]

  return (
    <div className="space-y-3 text-[12px]">
      <div className="flex flex-wrap gap-2 items-center">
        <span className="text-txt-muted">Status</span>
        <span className="font-mono">{r.done ? 'Completed' : 'In progress'}</span>
        {topTier ? (
          <>
            <span className="text-txt-muted">·</span>
            <span className="font-mono text-txt-primary">Tier {topTier}</span>
          </>
        ) : null}
        {r.pending_interrupt != null && String(r.pending_interrupt) !== 'false' && (
          <>
            <span className="text-txt-muted">·</span>
            <span className="font-mono text-amber-400">Awaiting approval</span>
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
            AI planner is running in fallback mode — results may be limited
          </div>
          <p className="text-txt-muted text-[10px]">
            Contact your administrator if this persists.
          </p>
        </div>
      )}

      {steps.length > 0 && (
        <div className="rounded-lg border border-line overflow-hidden">
          <div className="bg-bg-raised px-3 py-2 text-[11px] font-semibold text-txt-primary border-b border-line">
            Plan ({steps.length} step{steps.length === 1 ? '' : 's'})
          </div>
          <ul className="divide-y divide-line max-h-[220px] overflow-y-auto">
            {steps.map((s, idx) => (
              <li key={String(s.id)} className="px-3 py-2 text-[11px] space-y-0.5">
                <div className="flex flex-wrap gap-x-2 gap-y-0.5 items-center">
                  <span className="text-cyan-300/90 font-mono">{idx + 1}.</span>
                  {s.agent && <BadgeChip label={s.agent} />}
                  {s.tool && <BadgeChip label={s.tool} muted />}
                </div>
                <div className="text-txt-secondary">{s.description}</div>
              </li>
            ))}
          </ul>
        </div>
      )}

      {stepResults.length > 0 && (
        <div className="rounded-lg border border-line overflow-hidden">
          <div className="bg-bg-raised px-3 py-2 text-[11px] font-semibold text-txt-primary border-b border-line">
            Step outputs (full)
          </div>
          <ul className="divide-y divide-line max-h-[420px] overflow-y-auto">
            {stepResults.map((s) => (
              <li key={s.id} className="px-3 py-2.5 text-[11px] space-y-1">
                <div className="flex flex-wrap gap-2 items-center">
                  <BadgeChip label={s.agent} />
                  <span className="font-mono text-txt-muted">{s.id}</span>
                  <span className="text-txt-secondary">{s.status}</span>
                  {s.tier ? <span className="font-mono text-txt-primary">tier {s.tier}</span> : null}
                </div>
                <p className="text-txt-secondary whitespace-pre-wrap break-words leading-relaxed">
                  {s.output || '—'}
                </p>
              </li>
            ))}
          </ul>
        </div>
      )}

      {messages.length > 0 && (
        <div className="rounded-lg border border-line overflow-hidden">
          <div className="bg-bg-raised px-3 py-2 text-[11px] font-semibold text-txt-primary border-b border-line">
            Activity log ({messages.length}) — short summaries only; full text is above
          </div>
          <ul className="max-h-[140px] overflow-y-auto divide-y divide-line/50">
            {messages.slice(-40).map((line, i) => (
              <li key={i} className="px-3 py-1.5 text-[11px] text-txt-muted whitespace-pre-wrap break-all">
                {line}
              </li>
            ))}
          </ul>
        </div>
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
