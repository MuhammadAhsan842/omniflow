/**
 * ProviderBadge — Design System v1.0
 *
 * Surfaces the model provider that actually executed a step.
 * Required by the principle of honesty (the planner sometimes
 * dispatches to the wrong provider; the UI shows what was used,
 * never what was planned).
 *
 * Known providers get a colored dot and a canonical short label.
 * Unknown strings fall through to a neutral pill so the badge
 * never silently drops information.
 */
'use client'

import * as React from 'react'
import { cva, type VariantProps } from 'class-variance-authority'

import { cn } from '@/lib/cn'

export type KnownProvider =
  | 'openai'
  | 'anthropic'
  | 'google'
  | 'azure'
  | 'aws-bedrock'
  | 'cohere'
  | 'mistral'
  | 'local'
  | 'stub'

type DotTone = 'viz-1' | 'viz-2' | 'viz-3' | 'viz-4' | 'viz-5' | 'viz-6' | 'viz-7' | 'viz-8' | 'stub'

const providerMeta: Record<KnownProvider, { label: string; tone: DotTone }> = {
  openai: { label: 'OpenAI', tone: 'viz-3' },
  anthropic: { label: 'Anthropic', tone: 'viz-4' },
  google: { label: 'Google', tone: 'viz-2' },
  azure: { label: 'Azure', tone: 'viz-2' },
  'aws-bedrock': { label: 'Bedrock', tone: 'viz-7' },
  cohere: { label: 'Cohere', tone: 'viz-5' },
  mistral: { label: 'Mistral', tone: 'viz-8' },
  local: { label: 'Local', tone: 'viz-6' },
  stub: { label: 'Stub', tone: 'stub' },
}

function normalize(provider: string): { label: string; tone: DotTone } {
  const key = provider.trim().toLowerCase().replace(/_/g, '-') as KnownProvider
  const known = providerMeta[key]
  if (known) return known
  return { label: provider, tone: 'stub' }
}

// Tailwind v4 scans source for literal class strings — dynamic
// `bg-${tone}` would be invisible to the scanner. Switching here
// keeps every class literal in the source.
function dotClassForTone(tone: DotTone): string {
  switch (tone) {
    case 'viz-1':
      return 'bg-viz-1'
    case 'viz-2':
      return 'bg-viz-2'
    case 'viz-3':
      return 'bg-viz-3'
    case 'viz-4':
      return 'bg-viz-4'
    case 'viz-5':
      return 'bg-viz-5'
    case 'viz-6':
      return 'bg-viz-6'
    case 'viz-7':
      return 'bg-viz-7'
    case 'viz-8':
      return 'bg-viz-8'
    case 'stub':
      return 'bg-status-stub'
  }
}

const wrapperVariants = cva(
  [
    'inline-flex items-center gap-1.5 select-none font-medium tabular-nums',
    'rounded-pill border whitespace-nowrap',
    'transition-colors duration-ds-fast ease-ds-out',
  ].join(' '),
  {
    variants: {
      size: {
        sm: 'h-[20px] px-2 text-ds-xs tracking-wide',
        md: 'h-[24px] px-2.5 text-ds-sm tracking-wide',
      },
      surface: {
        muted: 'bg-surface-2 text-fg-secondary border-border-subtle',
        outline: 'bg-transparent text-fg-secondary border-border-default',
      },
    },
    defaultVariants: { size: 'sm', surface: 'muted' },
  }
)

export interface ProviderBadgeProps
  extends Omit<React.HTMLAttributes<HTMLSpanElement>, 'children'>,
    VariantProps<typeof wrapperVariants> {
  provider: string
  /** Hide the colored dot (label-only). */
  hideDot?: boolean
}

export const ProviderBadge = React.forwardRef<HTMLSpanElement, ProviderBadgeProps>(
  ({ provider, size, surface, hideDot = false, className, ...props }, ref) => {
    const { label, tone } = normalize(provider)
    const dotColor = dotClassForTone(tone)
    return (
      <span
        ref={ref}
        aria-label={`Provider: ${label}`}
        className={cn(wrapperVariants({ size, surface }), className)}
        {...props}
      >
        {!hideDot && <span aria-hidden className={cn('h-1.5 w-1.5 rounded-pill shrink-0', dotColor)} />}
        <span className="text-fg-primary">{label}</span>
      </span>
    )
  }
)
ProviderBadge.displayName = 'ProviderBadge'
