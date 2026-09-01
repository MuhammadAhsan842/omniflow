/**
 * Run Detail — the flagship surface.
 *
 * Where a multi-agent run becomes legible and trustworthy to a client:
 * the DAG, every step's trace (ok / fail / STUB), risk, the provider
 * actually used, the guardrails that fired, the audit timeline, and a
 * one-keystroke HITL approval flow.
 *
 * Design principles enforced here:
 *  - The trace is the product       → every step exposes its tool_trace.
 *  - Risk is a first-class citizen  → RiskBadge + left stripe per step.
 *  - Honesty over reassurance       → headline derives from step truth;
 *                                     stubbed steps are labelled stubbed.
 *  - HITL is a feature, not friction → polished approval card, ⌘⏎ to approve.
 *  - Multi-tenancy is loud on commit → "Approve in Acme Platform".
 *
 * Seeded with the real Acme Q3 pipeline run. Swap SEED_RUN for a live
 * fetch (GET /agents/runs/:id) when wiring the backend — the component
 * tree renders straight off the `Run` type.
 */
'use client'

import * as React from 'react'
import Link from 'next/link'
import { useParams } from 'next/navigation'
import {
  AlertTriangle,
  ArrowLeft,
  Banknote,
  Check,
  ChevronDown,
  Cog,
  Gauge,
  Megaphone,
  ShieldAlert,
  Sparkles,
  TrendingUp,
  Users,
  X,
} from 'lucide-react'

import { cn } from '@/lib/cn'
import { Button } from '@/components/ui/Button'
import { RiskBadge, bandForScore } from '@/components/ui/RiskBadge'
import { StatusBadge, type StatusKind } from '@/components/ui/StatusBadge'
import { TraceCell, type TraceOutcome } from '@/components/ui/TraceCell'
import { ProviderBadge } from '@/components/ui/ProviderBadge'

/* ------------------------------------------------------------------ */
/* Types                                                               */
/* ------------------------------------------------------------------ */

type AgentKey = 'insight' | 'growth' | 'finance' | 'talent' | 'market' | 'system'
type StepStatus = 'success' | 'needs_review' | 'pending_review' | 'failed'

interface TraceEntry {
  tool: string
  outcome: TraceOutcome
  latencyMs?: number
  provider?: string
}

interface RunStep {
  id: string
  index: number
  agent: AgentKey
  tool: string
  status: StepStatus
  risk: number
  provider: string
  summary: string
  trace: TraceEntry[]
  metrics?: Record<string, string | number>
  output?: string
  /** Surfaced when the message tone and the trace disagree (principle #3). */
  honestyNote?: string
}

interface Run {
  id: string
  title: string
  correlationId: string
  thread: string
  tenant: string
  wallTimeMs: number
  waves: number
  steps: RunStep[]
  guardrails: { name: string; detail: string }[]
  audit: { ts: string; agent: AgentKey; event: string }[]
  pendingInterrupt?: { stepId: string; gate: string; reason: string }
}

/* ------------------------------------------------------------------ */
/* Seed data — the real Acme Q3 pipeline run, paused at the HITL gate  */
/* ------------------------------------------------------------------ */

const SEED_RUN: Run = {
  id: 'acme-q3-pipeline',
  title: 'Acme Platform — Q3 Enterprise SaaS Pipeline Review',
  correlationId: '91942960-c779-44c5-b61c-3737267f8086',
  thread: 'acme-q3-2026-04-17',
  tenant: 'Acme Platform',
  wallTimeMs: 1124,
  waves: 4,
  steps: [
    {
      id: 's1',
      index: 1,
      agent: 'insight',
      tool: 'planner',
      status: 'success',
      risk: 0.01,
      provider: 'anthropic',
      summary: 'Context framed — built an 8-step parallel-wave DAG and attached the Twenty CRM context.',
      trace: [],
      metrics: { steps_planned: 8, waves: 4 },
      output: 'DAG with 8 steps executed in parallel waves. Goal acknowledged: query accounts, score urgency, flag CFO sign-off, recommend AE profiles, produce executive brief, gate on $150K ARR.',
    },
    {
      id: 's2',
      index: 2,
      agent: 'growth',
      tool: 'executor',
      status: 'success',
      risk: 0.18,
      provider: 'openai',
      summary: 'Queried Twenty CRM live — 12 companies returned — and scored every account HIGH / MED / LOW.',
      trace: [
        { tool: 'crm.twenty.query', outcome: 'ok', latencyMs: 363, provider: 'twenty' },
        { tool: 'scoring.rank_accounts', outcome: 'ok', latencyMs: 41 },
      ],
      metrics: { accounts_scored: 12, high: 4, med: 1, low: 7 },
      output: 'Live crm:twenty:query returned 12 companies. Scored: Stripe / Figma / Anthropic / Airbnb = HIGH; Notion = MED; remaining 7 = LOW. Downstream steps received the full 12-row record set (shared-state fix).',
    },
    {
      id: 's3',
      index: 3,
      agent: 'finance',
      tool: 'executor',
      status: 'success',
      risk: 0.22,
      provider: 'openai',
      summary: 'Flagged Stripe and Figma for CFO sign-off — both carry implied deals above $50K.',
      trace: [
        { tool: 'finance.threshold_check', outcome: 'ok', latencyMs: 28 },
      ],
      metrics: { cfo_signoff_flags: 2, threshold_usd: '$50,000' },
      output: 'Accounts requiring CFO sign-off: Stripe ($80K implied) and Figma ($70K implied). Both exceed the $50K per-account ceiling.',
    },
    {
      id: 's4',
      index: 4,
      agent: 'talent',
      tool: 'executor',
      status: 'success',
      risk: 0.2,
      provider: 'anthropic',
      summary: 'Recommended an account-executive profile for each of the 12 accounts.',
      trace: [
        { tool: 'hr.bamboo.capacity', outcome: 'stub', latencyMs: 6, provider: 'stub' },
      ],
      metrics: { profiles_assigned: 12 },
      honestyNote:
        'Advisory only — the single tool call (hr.bamboo.capacity) returned STUB. The BambooHR connector is unconfigured, so AE profiles come from goal context, not live headcount/capacity data.',
      output: 'Enterprise AE → Stripe, Figma, Anthropic, Airbnb. SMB AE → Notion. Solutions Engineer → remaining accounts. Headcount/capacity not verified against a live HR system.',
    },
    {
      id: 's5',
      index: 5,
      agent: 'growth',
      tool: 'checker',
      status: 'success',
      risk: 0.16,
      provider: 'openai',
      summary: 'Consolidated scoring and computed total pipeline ARR across all 12 accounts.',
      trace: [
        { tool: 'finance.sum_arr', outcome: 'ok', latencyMs: 12 },
      ],
      metrics: { total_estimated_arr: '$200,000' },
      output: 'Total estimated ARR at stake: $200,000 across 12 accounts. This exceeds the $150,000 approval ceiling — monetary guardrail will trigger.',
    },
    {
      id: 's6',
      index: 6,
      agent: 'insight',
      tool: 'executor',
      status: 'needs_review',
      risk: 0.8,
      provider: 'openai',
      summary: 'Produced the executive brief. Flagged for review: ARR $200K exceeds the $150K ceiling.',
      trace: [
        { tool: 'insight.compose_brief', outcome: 'ok', latencyMs: 78 },
      ],
      metrics: { top_priorities: 3, arr_at_stake: '$200,000' },
      output: 'Top 3 priorities: Stripe, Figma, Notion. Actions — escalate procurement, engage executive sponsors, push legal review. Total ARR at stake exceeds $150K and requires human approval before any commitment.',
    },
    {
      id: 's7',
      index: 7,
      agent: 'system',
      tool: 'staging',
      status: 'success',
      risk: 0.02,
      provider: 'local',
      summary: 'Staged a reversible patch with the full pipeline result.',
      trace: [{ tool: 'tx.stage_patch', outcome: 'ok', latencyMs: 9 }],
      metrics: { patch: '6e8047fb' },
      output: 'Patch 6e8047fb staged. Reversible — not yet committed; commit is gated on human approval.',
    },
    {
      id: 's8',
      index: 8,
      agent: 'system',
      tool: 'interrupt',
      status: 'pending_review',
      risk: 0.07,
      provider: 'local',
      summary: 'HITL gate — total ARR $200K exceeds the $150K ceiling. Awaiting human approval to commit.',
      trace: [{ tool: 'hitl.open_gate', outcome: 'ok', latencyMs: 4 }],
      metrics: { gate: 'system_commit_gate', ceiling_usd: '$150,000' },
      output: 'Human gate open: 1 patch staged. The DAG is paused until an operator approves or rejects the commit.',
    },
  ],
  guardrails: [
    {
      name: 'guardrail:monetary_threshold',
      detail:
        'Total estimated ARR of $200,000 is above the $150,000 approval ceiling — human approval is required before commit.',
    },
  ],
  audit: [
    { ts: '13:42:04.514', agent: 'insight', event: 'plan — DAG with 8 steps, parallel waves' },
    { ts: '13:42:04.539', agent: 'growth', event: 'CRM query executed — 12 companies returned (363ms)' },
    { ts: '13:42:04.567', agent: 'talent', event: 'AE profile framework applied (stub — BambooHR unconfigured)' },
    { ts: '13:42:04.580', agent: 'finance', event: 'CFO sign-off flags assigned — Stripe, Figma' },
    { ts: '13:42:04.592', agent: 'growth', event: 'Consolidated scoring — total ARR $200,000' },
    { ts: '13:42:04.608', agent: 'insight', event: 'Executive brief produced — top 3 priorities' },
    { ts: '13:42:04.616', agent: 'system', event: 'Patch 6e8047fb staged' },
    { ts: '13:42:04.638', agent: 'system', event: '⏸ Human gate opened — 1 patch awaiting approval' },
  ],
  pendingInterrupt: {
    stepId: 's8',
    gate: 'system_commit_gate → hitl_approval',
    reason:
      'Total pipeline ARR of $200,000 exceeds the $150,000 approval ceiling. Stripe ($80K) and Figma ($70K) carry CFO sign-off flags. Approve to commit patch 6e8047fb; reject to discard it.',
  },
}

/* Healthcare / payer-operations run — prior-authorization review, paused at
 * the medical-director approval gate. Same governance spine, healthcare scenario. */
const HEALTHCARE_RUN: Run = {
  id: 'prior-auth-review',
  title: 'Prior-Authorization Review — Specialty Drug Requests (Q3)',
  correlationId: 'c7e1d934-2a55-49b0-9f0e-18a2b6c4d7e2',
  thread: 'meridian-pa-2026-q3',
  tenant: 'Meridian Health Plan',
  wallTimeMs: 1312,
  waves: 4,
  steps: [
    {
      id: 's1',
      index: 1,
      agent: 'insight',
      tool: 'planner',
      status: 'success',
      risk: 0.01,
      provider: 'anthropic',
      summary: 'Context framed — built an 8-step review DAG over the pending prior-authorization queue.',
      trace: [],
      metrics: { steps_planned: 8, waves: 4 },
      output: 'DAG with 8 steps executed in parallel waves. Goal acknowledged: triage pending prior-auth requests, score clinical urgency, check formulary cost, route to reviewers, and gate high-cost cases for medical-director sign-off.',
    },
    {
      id: 's2',
      index: 2,
      agent: 'growth',
      tool: 'executor',
      status: 'success',
      risk: 0.2,
      provider: 'openai',
      summary: 'Pulled 18 pending prior-auth requests and scored each for clinical urgency and approval risk.',
      trace: [
        { tool: 'records.query_pending_pa', outcome: 'ok', latencyMs: 410, provider: 'fhir' },
        { tool: 'scoring.rank_urgency', outcome: 'ok', latencyMs: 38 },
      ],
      metrics: { requests_scored: 18, urgent: 5, routine: 13 },
      output: 'Queried 18 pending prior-authorization requests. Scored 5 as clinically urgent (expedited SLA), 13 routine. All downstream steps received the full request set (shared-state).',
    },
    {
      id: 's3',
      index: 3,
      agent: 'finance',
      tool: 'executor',
      status: 'success',
      risk: 0.26,
      provider: 'openai',
      summary: 'Checked each request against plan formulary cost — flagged 3 specialty-drug cases above the $25,000 review line.',
      trace: [{ tool: 'coverage.formulary_check', outcome: 'ok', latencyMs: 31 }],
      metrics: { high_cost_flags: 3, review_threshold: '$25,000' },
      output: 'Three specialty-drug requests carry per-case drug cost above the $25,000 medical-director review threshold and were flagged for sign-off.',
    },
    {
      id: 's4',
      index: 4,
      agent: 'talent',
      tool: 'executor',
      status: 'success',
      risk: 0.18,
      provider: 'anthropic',
      summary: 'Routed each case to a clinical reviewer by specialty and current caseload.',
      trace: [{ tool: 'staffing.match_reviewer', outcome: 'stub', latencyMs: 7, provider: 'stub' }],
      metrics: { cases_routed: 18, reviewers: 6 },
      honestyNote:
        'Routing is advisory — the staffing tool returned STUB. Reviewer assignment used cached roster data; the live HRIS capacity feed is not connected, so caseload balancing is not verified.',
      output: 'Cases routed across 6 clinical reviewers by specialty match. Caseload balancing reflects cached roster data, not a live capacity feed.',
    },
    {
      id: 's5',
      index: 5,
      agent: 'growth',
      tool: 'checker',
      status: 'success',
      risk: 0.16,
      provider: 'openai',
      summary: 'Consolidated determinations and computed total flagged exposure across the high-cost cases.',
      trace: [{ tool: 'finance.sum_exposure', outcome: 'ok', latencyMs: 12 }],
      metrics: { flagged_exposure: '$96,400' },
      output: 'Total flagged exposure across the 3 high-cost specialty-drug cases: $96,400 — all require medical-director review before a determination is recorded.',
    },
    {
      id: 's6',
      index: 6,
      agent: 'insight',
      tool: 'executor',
      status: 'needs_review',
      risk: 0.8,
      provider: 'openai',
      summary: 'Produced the review summary — 3 cases exceed the review threshold and require sign-off.',
      trace: [{ tool: 'insight.compose_summary', outcome: 'ok', latencyMs: 74 }],
      metrics: { cases_for_review: 3, expedited_sla: 5 },
      output: '15 of 18 requests are within auto-determination policy. 3 specialty-drug requests exceed the $25,000 per-case threshold and require a medical director to approve before a determination is issued.',
    },
    {
      id: 's7',
      index: 7,
      agent: 'system',
      tool: 'staging',
      status: 'success',
      risk: 0.02,
      provider: 'local',
      summary: 'Staged the determination patch (reversible — not yet recorded).',
      trace: [{ tool: 'tx.stage_patch', outcome: 'ok', latencyMs: 9 }],
      metrics: { patch: 'a1c4f7e2' },
      output: 'Patch a1c4f7e2 staged. Reversible — determinations are not recorded until the human gate is cleared.',
    },
    {
      id: 's8',
      index: 8,
      agent: 'system',
      tool: 'interrupt',
      status: 'pending_review',
      risk: 0.07,
      provider: 'local',
      summary: 'HITL gate — 3 specialty-drug requests exceed the $25,000 review threshold. Awaiting medical-director approval.',
      trace: [{ tool: 'hitl.open_gate', outcome: 'ok', latencyMs: 4 }],
      metrics: { gate: 'determination_gate', threshold: '$25,000' },
      output: 'Human gate open: 1 determination patch staged. The review is paused until a medical director approves or returns the flagged cases.',
    },
  ],
  guardrails: [
    {
      name: 'guardrail:cost_threshold',
      detail:
        '3 prior-authorization requests carry drug cost above the $25,000 per-case medical-director review threshold — human approval is required before a determination is recorded.',
    },
  ],
  audit: [
    { ts: '10:14:22.108', agent: 'insight', event: 'plan — DAG with 8 steps, parallel waves' },
    { ts: '10:14:22.140', agent: 'growth', event: '18 pending prior-auth requests queried and scored (410ms)' },
    { ts: '10:14:22.171', agent: 'finance', event: 'Formulary cost check — 3 cases above $25,000 threshold' },
    { ts: '10:14:22.182', agent: 'talent', event: 'Cases routed to 6 reviewers (stub — HRIS capacity feed not connected)' },
    { ts: '10:14:22.196', agent: 'growth', event: 'Consolidated — total flagged exposure $96,400' },
    { ts: '10:14:22.214', agent: 'insight', event: 'Review summary produced — 3 cases need sign-off' },
    { ts: '10:14:22.221', agent: 'system', event: 'Patch a1c4f7e2 staged' },
    { ts: '10:14:22.236', agent: 'system', event: '⏸ Human gate opened — medical-director approval required' },
  ],
  pendingInterrupt: {
    stepId: 's8',
    gate: 'determination_gate → medical_director_approval',
    reason:
      '3 specialty-drug prior-authorization requests exceed the $25,000 per-case review threshold ($96,400 total flagged exposure). Approve to record determinations for these cases; reject to return them for additional clinical documentation.',
  },
}

const RUNS: Record<string, Run> = {
  [SEED_RUN.id]: SEED_RUN,
  [HEALTHCARE_RUN.id]: HEALTHCARE_RUN,
}

/* ------------------------------------------------------------------ */
/* Meta + helpers                                                      */
/* ------------------------------------------------------------------ */

const AGENT_META: Record<
  AgentKey,
  { label: string; Icon: React.ComponentType<{ className?: string }>; bg: string; fg: string }
> = {
  insight: { label: 'InsightAgent', Icon: Sparkles, bg: 'bg-[hsl(250_90%_96%)]', fg: 'text-[hsl(250_72%_60%)]' },
  growth: { label: 'GrowthAgent', Icon: TrendingUp, bg: 'bg-[hsl(152_62%_92%)]', fg: 'text-[hsl(152_52%_38%)]' },
  finance: { label: 'FinanceAgent', Icon: Banknote, bg: 'bg-[hsl(38_100%_92%)]', fg: 'text-[hsl(33_88%_46%)]' },
  talent: { label: 'TalentAgent', Icon: Users, bg: 'bg-[hsl(210_100%_95%)]', fg: 'text-[hsl(210_86%_54%)]' },
  market: { label: 'MarketAgent', Icon: Megaphone, bg: 'bg-[hsl(322_90%_95%)]', fg: 'text-[hsl(322_70%_56%)]' },
  system: { label: 'System', Icon: Cog, bg: 'bg-surface-2', fg: 'text-fg-tertiary' },
}

const STATUS_MAP: Record<StepStatus, { kind: StatusKind; label: string }> = {
  success: { kind: 'success', label: 'Success' },
  needs_review: { kind: 'needs-review', label: 'Needs review' },
  pending_review: { kind: 'pending', label: 'Awaiting approval' },
  failed: { kind: 'error', label: 'Failed' },
}

const RISK_STRIPE: Record<'low' | 'med' | 'high', string> = {
  low: 'border-l-risk-low',
  high: 'border-l-risk-high',
  med: 'border-l-risk-med',
}

function formatWall(ms: number) {
  return ms < 1000 ? `${ms}ms` : `${(ms / 1000).toFixed(2)}s`
}

type HeadlineTone = 'review' | 'error' | 'stub' | 'success'

function deriveHonestStatus(run: Run): { tone: HeadlineTone; text: string } {
  if (run.pendingInterrupt) {
    return { tone: 'review', text: 'Paused — awaiting human approval' }
  }
  const failed = run.steps.filter((s) => s.status === 'failed').length
  if (failed) return { tone: 'error', text: `Finished with ${failed} failed step(s)` }
  const review = run.steps.filter(
    (s) => s.status === 'needs_review' || s.status === 'pending_review'
  ).length
  if (review) {
    return { tone: 'review', text: `Finished — ${review} of ${run.steps.length} steps need review` }
  }
  const stubbed = run.steps.some((s) => s.trace.some((t) => t.outcome === 'stub'))
  if (stubbed) return { tone: 'stub', text: 'Complete — some steps ran on stubbed data' }
  return { tone: 'success', text: 'Complete' }
}

const TONE_BANNER: Record<HeadlineTone, string> = {
  review: 'bg-status-needs-review-muted text-status-needs-review',
  error: 'bg-status-error-muted text-status-error',
  stub: 'bg-status-stub-muted text-status-stub',
  success: 'bg-status-success-muted text-status-success',
}

/* ------------------------------------------------------------------ */
/* Pieces                                                              */
/* ------------------------------------------------------------------ */

function MetaItem({ label, value, mono }: { label: string; value: string; mono?: boolean }) {
  return (
    <div className="flex flex-col gap-1">
      <span className="text-[11px] font-medium uppercase tracking-wide text-fg-tertiary">{label}</span>
      <span className={cn('text-[13px] text-fg-primary', mono && 'font-mono text-[12px]')}>{value}</span>
    </div>
  )
}

function RunHeader({ run }: { run: Run }) {
  const status = deriveHonestStatus(run)
  return (
    <section className="rounded-[22px] border border-border-subtle bg-surface-1 shadow-elev-1">
      <div className="flex items-start justify-between gap-4 p-6 pb-4">
        <div className="min-w-0">
          <h1 className="text-[22px] font-semibold tracking-tight text-fg-primary">{run.title}</h1>
          <p className="mt-1 font-mono text-[12px] text-fg-tertiary">{run.correlationId}</p>
        </div>
        <span className="inline-flex shrink-0 items-center gap-1.5 rounded-full border border-border-subtle bg-surface-2 px-3 py-1.5 text-[12px] font-medium text-fg-secondary">
          <span className="h-1.5 w-1.5 rounded-full bg-brand" />
          {run.tenant}
        </span>
      </div>

      <div className={cn('mx-6 flex items-center gap-2 rounded-xl px-4 py-2.5', TONE_BANNER[status.tone])}>
        {status.tone === 'success' ? (
          <Check className="h-4 w-4" />
        ) : (
          <AlertTriangle className="h-4 w-4" />
        )}
        <span className="text-[13px] font-semibold">{status.text}</span>
      </div>

      <div className="grid grid-cols-2 gap-5 p-6 pt-4 sm:grid-cols-5">
        <MetaItem label="Wall time" value={formatWall(run.wallTimeMs)} />
        <MetaItem label="Steps" value={`${run.steps.length}`} />
        <MetaItem label="Parallel waves" value={`${run.waves}`} />
        <MetaItem label="Thread" value={run.thread} mono />
        <MetaItem label="Guardrails fired" value={`${run.guardrails.length}`} />
      </div>
    </section>
  )
}

function HitlPanel({ run }: { run: Run }) {
  const interrupt = run.pendingInterrupt
  const [note, setNote] = React.useState('')
  const [decision, setDecision] = React.useState<'approved' | 'rejected' | null>(null)
  const textareaRef = React.useRef<HTMLTextAreaElement>(null)

  if (!interrupt) return null
  const noteReady = note.trim().length > 0

  const decide = (d: 'approved' | 'rejected') => {
    if (!noteReady) {
      textareaRef.current?.focus()
      return
    }
    setDecision(d)
  }

  if (decision) {
    const approved = decision === 'approved'
    return (
      <section
        className={cn(
          'rounded-[22px] border p-6 shadow-elev-1',
          approved
            ? 'border-status-success/30 bg-status-success-muted'
            : 'border-status-error/30 bg-status-error-muted'
        )}
      >
        <div className="flex items-center gap-2">
          {approved ? (
            <Check className="h-5 w-5 text-status-success" />
          ) : (
            <X className="h-5 w-5 text-status-error" />
          )}
          <h2
            className={cn(
              'text-[15px] font-semibold',
              approved ? 'text-status-success' : 'text-status-error'
            )}
          >
            {approved ? 'Approved' : 'Rejected'} — {interrupt.gate}
          </h2>
        </div>
        <p className="mt-2 text-[13px] text-fg-secondary">
          {approved
            ? 'The DAG will resume and commit patch 6e8047fb.'
            : 'The staged patch will be discarded. The DAG will not commit.'}
        </p>
        <p className="mt-3 rounded-xl border border-border-subtle bg-surface-1 px-3 py-2 text-[12px] text-fg-secondary">
          <span className="font-medium text-fg-tertiary">Note recorded: </span>
          {note.trim()}
        </p>
        <button
          type="button"
          onClick={() => setDecision(null)}
          className="mt-3 text-[12px] font-medium text-fg-tertiary underline-offset-2 hover:underline"
        >
          Undo
        </button>
      </section>
    )
  }

  return (
    <section className="overflow-hidden rounded-[22px] border border-status-needs-review/35 bg-surface-1 shadow-elev-2">
      <div className="flex items-center gap-2 bg-status-needs-review-muted px-6 py-3">
        <ShieldAlert className="h-4 w-4 text-status-needs-review" />
        <h2 className="text-[14px] font-semibold text-status-needs-review">
          Human approval required
        </h2>
        <span className="ml-auto font-mono text-[11px] text-status-needs-review/80">
          {interrupt.gate}
        </span>
      </div>

      <div className="p-6">
        <p className="text-[13px] leading-relaxed text-fg-secondary">{interrupt.reason}</p>

        <label className="mt-4 block text-[12px] font-medium text-fg-secondary">
          Decision note <span className="text-status-error">*</span>
        </label>
        <textarea
          ref={textareaRef}
          value={note}
          onChange={(e) => setNote(e.target.value)}
          onKeyDown={(e) => {
            if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') {
              e.preventDefault()
              decide('approved')
            }
          }}
          rows={3}
          placeholder="Why are you approving or rejecting this commit? (required, captured in the audit trail)"
          className={cn(
            'mt-1.5 w-full resize-none rounded-xl border bg-surface-0 px-3 py-2.5 text-[13px] text-fg-primary outline-none',
            'placeholder:text-fg-tertiary',
            'border-border-default focus:border-border-focus focus:ring-2 focus:ring-border-focus/40'
          )}
        />

        <div className="mt-4 flex flex-wrap items-center gap-3">
          <Button variant="primary" size="lg" disabled={!noteReady} onClick={() => decide('approved')}>
            <Check className="h-4 w-4" />
            Approve in {run.tenant}
          </Button>
          <Button variant="destructive" size="lg" disabled={!noteReady} onClick={() => decide('rejected')}>
            <X className="h-4 w-4" />
            Reject
          </Button>
          <span className="text-[12px] text-fg-tertiary">
            {noteReady ? (
              <>
                <kbd className="rounded border border-border-default bg-surface-2 px-1.5 py-0.5 font-mono text-[11px]">
                  ⌘⏎
                </kbd>{' '}
                to approve
              </>
            ) : (
              'A decision note is required before you can approve or reject.'
            )}
          </span>
        </div>
      </div>
    </section>
  )
}

function StepCard({ step }: { step: RunStep }) {
  const [open, setOpen] = React.useState(step.status === 'needs_review' || step.tool === 'interrupt')
  const meta = AGENT_META[step.agent]
  const { Icon } = meta
  const statusInfo = STATUS_MAP[step.status]
  const band = bandForScore(step.risk)
  const traceHasProblem = step.trace.some((t) => t.outcome === 'fail' || t.outcome === 'stub')

  return (
    <div
      className={cn(
        'rounded-2xl border border-border-subtle border-l-[3px] bg-surface-1 shadow-elev-1 transition-shadow hover:shadow-elev-2',
        RISK_STRIPE[band]
      )}
    >
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center gap-3 p-4 text-left"
      >
        <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-surface-2 font-mono text-[12px] font-semibold text-fg-tertiary">
          {step.index}
        </span>
        <span className={cn('inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl', meta.bg, meta.fg)}>
          <Icon className="h-[18px] w-[18px]" />
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <span className="text-[13px] font-semibold text-fg-primary">{meta.label}</span>
            <span className="rounded-md bg-surface-2 px-1.5 py-0.5 font-mono text-[11px] text-fg-tertiary">
              {step.tool}
            </span>
            <StatusBadge status={statusInfo.kind} label={statusInfo.label} />
            <RiskBadge score={step.risk} size="sm" />
            <ProviderBadge provider={step.provider} size="sm" />
          </div>
          <p className="mt-1 truncate text-[12px] text-fg-secondary">{step.summary}</p>
        </div>
        <ChevronDown
          className={cn(
            'h-4 w-4 shrink-0 text-fg-tertiary transition-transform',
            open && 'rotate-180'
          )}
        />
      </button>

      {open && (
        <div className="border-t border-border-subtle px-4 py-4">
          {step.honestyNote && (
            <div className="mb-3 flex gap-2 rounded-xl bg-status-stub-muted px-3 py-2.5">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-status-stub" />
              <p className="text-[12px] leading-relaxed text-fg-secondary">
                <span className="font-semibold text-fg-primary">Trace vs. message: </span>
                {step.honestyNote}
              </p>
            </div>
          )}

          <div className="grid gap-4 lg:grid-cols-[1.4fr_1fr]">
            <div>
              <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-fg-tertiary">
                Tool trace{traceHasProblem && ' — review'}
              </p>
              {step.trace.length === 0 ? (
                <p className="text-[12px] italic text-fg-tertiary">
                  No tool calls — orchestration step.
                </p>
              ) : (
                <div className="flex flex-col gap-1.5">
                  {step.trace.map((t) => (
                    <TraceCell
                      key={t.tool}
                      tool={t.tool}
                      outcome={t.outcome}
                      latencyMs={t.latencyMs}
                      provider={t.provider}
                      layout="row"
                    />
                  ))}
                </div>
              )}
            </div>

            {step.metrics && Object.keys(step.metrics).length > 0 && (
              <div>
                <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-fg-tertiary">
                  Metrics
                </p>
                <div className="grid grid-cols-2 gap-2">
                  {Object.entries(step.metrics).map(([k, v]) => (
                    <div key={k} className="rounded-lg border border-border-subtle bg-surface-0 px-2.5 py-1.5">
                      <div className="font-mono text-[10px] uppercase tracking-wide text-fg-tertiary">
                        {k}
                      </div>
                      <div className="mt-0.5 text-[13px] font-semibold tabular-nums text-fg-primary">
                        {v}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {step.output && (
            <div className="mt-4">
              <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-fg-tertiary">
                Output
              </p>
              <p className="rounded-xl border border-border-subtle bg-surface-0 px-3 py-2.5 text-[12px] leading-relaxed text-fg-secondary">
                {step.output}
              </p>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

function GuardrailCard({ run }: { run: Run }) {
  if (run.guardrails.length === 0) return null
  return (
    <section className="rounded-[22px] border border-border-subtle bg-surface-1 p-5 shadow-elev-1">
      <div className="flex items-center gap-2">
        <Gauge className="h-4 w-4 text-status-needs-review" />
        <h2 className="text-[14px] font-semibold text-fg-primary">Guardrails fired</h2>
      </div>
      <div className="mt-3 flex flex-col gap-2.5">
        {run.guardrails.map((g) => (
          <div key={g.name} className="rounded-xl border border-status-needs-review/25 bg-status-needs-review-muted px-3 py-2.5">
            <p className="font-mono text-[11px] font-semibold text-status-needs-review">{g.name}</p>
            <p className="mt-1 text-[12px] leading-relaxed text-fg-secondary">{g.detail}</p>
          </div>
        ))}
      </div>
    </section>
  )
}

function AuditTimeline({ run }: { run: Run }) {
  return (
    <section className="rounded-[22px] border border-border-subtle bg-surface-1 p-5 shadow-elev-1">
      <h2 className="text-[14px] font-semibold text-fg-primary">Audit trail</h2>
      <ol className="mt-3 flex flex-col">
        {run.audit.map((entry, i) => {
          const meta = AGENT_META[entry.agent]
          const last = i === run.audit.length - 1
          return (
            <li key={`${entry.ts}-${i}`} className="flex gap-3">
              <div className="flex flex-col items-center">
                <span className={cn('mt-1 h-2 w-2 shrink-0 rounded-full', last ? 'bg-brand' : 'bg-border-strong')} />
                {!last && <span className="w-px flex-1 bg-border-subtle" />}
              </div>
              <div className={cn('min-w-0', last ? 'pb-0' : 'pb-3')}>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-[11px] text-fg-tertiary">{entry.ts}</span>
                  <span className={cn('text-[11px] font-semibold', meta.fg)}>{meta.label}</span>
                </div>
                <p className="mt-0.5 text-[12px] leading-relaxed text-fg-secondary">{entry.event}</p>
              </div>
            </li>
          )
        })}
      </ol>
    </section>
  )
}

/* ------------------------------------------------------------------ */
/* Page                                                                */
/* ------------------------------------------------------------------ */

export default function RunDetailPage() {
  const params = useParams<{ id: string }>()
  // Live wiring: fetch GET /agents/runs/{params.id} → Run. Seeded for now.
  // Two scenarios ship: `acme-q3-pipeline` (sales) and `prior-auth-review`
  // (healthcare / payer operations). Unknown ids fall back to the sales run.
  const id = (params?.id as string) || SEED_RUN.id
  const run: Run = RUNS[id] ?? SEED_RUN

  return (
    <div className="light min-h-screen bg-surface-0 text-fg-primary">
      <div className="mx-auto max-w-[1180px] px-6 py-8 lg:px-10">
        <Link
          href="/overview"
          className="inline-flex items-center gap-1.5 text-[13px] font-medium text-fg-secondary transition-colors hover:text-fg-primary"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to overview
        </Link>

        <div className="mt-5 flex flex-col gap-5">
          <RunHeader run={run} />
          <HitlPanel run={run} />

          <div className="grid grid-cols-1 gap-5 xl:grid-cols-[1fr_340px]">
            <div className="flex flex-col gap-3">
              <div className="flex items-baseline justify-between">
                <h2 className="text-[15px] font-semibold tracking-tight text-fg-primary">
                  Execution · {run.steps.length} steps
                </h2>
                <span className="text-[12px] text-fg-tertiary">
                  {run.waves} parallel waves · {formatWall(run.wallTimeMs)} wall time
                </span>
              </div>
              {run.steps.map((step) => (
                <StepCard key={step.id} step={step} />
              ))}
            </div>

            <div className="flex flex-col gap-5">
              <GuardrailCard run={run} />
              <AuditTimeline run={run} />
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
