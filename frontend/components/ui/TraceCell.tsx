/**
 * TraceCell — Design System v1.0
 *
 * Represents one tool call from a tool_trace. Embodies principle #1:
 * "The trace is the product." Cells are clickable so every result has
 * a one-click path to its full trace.
 *
 * Compact layout suitable for table rows (default `inline`) and a
 * roomier `row` variant for stacked lists. Latency renders in monospace
 * so columns line up visually.
 */
'use client'

import * as React from 'react'
import { cva, type VariantProps } from 'class-variance-authority'

import { cn } from '@/lib/cn'

export type TraceOutcome = 'ok' | 'fail' | 'stub' | 'skipped'

const outcomeLabel: Record<TraceOutcome, string> = {
  ok: 'OK',
  fail: 'FAIL',
  stub: 'STUB',
  skipped: 'SKIP',
}

const wrapperVariants = cva(
  [
    'group inline-flex items-center gap-2 text-left',
    'rounded-ds-sm font-mono text-ds-sm tabular-nums',
    'transition-colors duration-ds-fast ease-ds-out',
    'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-border-focus',
  ].join(' '),
  {
    variants: {
      layout: {
        inline: 'px-1.5 py-0.5 hover:bg-surface-2',
        row: 'w-full px-3 py-2 border border-border-subtle hover:border-border-default hover:bg-surface-2',
      },
    },
    defaultVariants: { layout: 'inline' },
  }
)

const dotVariants = cva('h-2 w-2 rounded-pill shrink-0', {
  variants: {
    outcome: {
      ok: 'bg-trace-ok',
      fail: 'bg-trace-fail',
      stub: 'bg-trace-stub',
      skipped: 'bg-trace-skipped',
    },
  },
  defaultVariants: { outcome: 'ok' },
})

const outcomeBadgeVariants = cva(
  'inline-flex h-[18px] items-center px-1.5 rounded-ds-sm border text-ds-xs font-semibold tracking-wide',
  {
    variants: {
      outcome: {
        ok: 'bg-trace-ok/10 text-trace-ok border-trace-ok/30',
        fail: 'bg-trace-fail/10 text-trace-fail border-trace-fail/30',
        stub: 'bg-trace-stub/10 text-trace-stub border-trace-stub/30',
        skipped: 'bg-trace-skipped/10 text-trace-skipped border-trace-skipped/30',
      },
    },
    defaultVariants: { outcome: 'ok' },
  }
)

function formatLatency(ms: number | undefined) {
  if (ms == null || !Number.isFinite(ms)) return null
  if (ms < 1000) return `${Math.round(ms)}ms`
  return `${(ms / 1000).toFixed(2)}s`
}

export interface TraceCellProps
  extends Omit<React.ButtonHTMLAttributes<HTMLButtonElement>, 'onClick'>,
    VariantProps<typeof wrapperVariants> {
  /** Tool identifier, e.g. "crm.getDeal" */
  tool: string
  outcome: TraceOutcome
  latencyMs?: number
  /** Click to open the full trace panel. */
  onOpen?: () => void
  /** Optional provider tag rendered to the right. */
  provider?: string
}

export const TraceCell = React.forwardRef<HTMLButtonElement, TraceCellProps>(
  (
    { tool, outcome, latencyMs, layout, onOpen, provider, className, type = 'button', ...props },
    ref
  ) => {
    const latency = formatLatency(latencyMs)
    return (
      <button
        ref={ref}
        type={type}
        onClick={onOpen}
        className={cn(wrapperVariants({ layout }), className)}
        aria-label={`Open trace for ${tool} — ${outcomeLabel[outcome]}${latency ? `, ${latency}` : ''}`}
        {...props}
      >
        <span aria-hidden className={dotVariants({ outcome })} />
        <span className="text-fg-primary truncate">{tool}</span>
        <span className={outcomeBadgeVariants({ outcome })}>{outcomeLabel[outcome]}</span>
        {latency && <span className="text-fg-tertiary">{latency}</span>}
        {provider && (
          <span className="ml-auto text-fg-tertiary font-sans text-ds-xs uppercase tracking-wide">
            {provider}
          </span>
        )}
      </button>
    )
  }
)
TraceCell.displayName = 'TraceCell'
