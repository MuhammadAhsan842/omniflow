/**
 * RiskBadge — Design System v1.0
 *
 * Surfaces a 0.0–1.0 risk score as a first-class visual citizen
 * (principle #2: "Risk is a first-class visual citizen"). Three
 * variants:
 *
 *   - inline:  pill chip suitable for inline lists, tables, headers
 *   - stripe:  vertical accent stripe + corner score, for wrapping a
 *              container (use as a child of `position: relative`)
 *   - corner:  absolutely-positioned chip pinned to the top-right of
 *              its container (parent must be `relative`)
 *
 * Band thresholds match the design-tokens.css comment:
 *   < 0.3 → low      (--risk-low)
 *   < 0.7 → med      (--risk-med)
 *   ≥ 0.7 → high     (--risk-high)
 */
'use client'

import * as React from 'react'
import { cva, type VariantProps } from 'class-variance-authority'

import { cn } from '@/lib/cn'

export type RiskBand = 'low' | 'med' | 'high'

export function bandForScore(score: number): RiskBand {
  if (score < 0.3) return 'low'
  if (score < 0.7) return 'med'
  return 'high'
}

const labelForBand: Record<RiskBand, string> = {
  low: 'Low risk',
  med: 'Medium risk',
  high: 'High risk',
}

const chipVariants = cva(
  [
    'inline-flex items-center gap-1.5 select-none font-medium tabular-nums',
    'rounded-pill border',
    'transition-colors duration-ds-fast ease-ds-out',
  ].join(' '),
  {
    variants: {
      band: {
        low: 'bg-risk-low-muted text-risk-low border-risk-low/25',
        med: 'bg-risk-med-muted text-risk-med border-risk-med/25',
        high: 'bg-risk-high-muted text-risk-high border-risk-high/30',
      },
      size: {
        sm: 'h-[20px] px-2 text-ds-xs tracking-wide',
        md: 'h-[24px] px-2.5 text-ds-sm tracking-wide',
      },
    },
    defaultVariants: { band: 'low', size: 'sm' },
  }
)

const dotVariants = cva('h-1.5 w-1.5 rounded-pill shrink-0', {
  variants: {
    band: {
      low: 'bg-risk-low',
      med: 'bg-risk-med',
      high: 'bg-risk-high',
    },
  },
  defaultVariants: { band: 'low' },
})

export interface RiskBadgeProps
  extends Omit<React.HTMLAttributes<HTMLSpanElement>, 'children'>,
    Pick<VariantProps<typeof chipVariants>, 'size'> {
  /** Risk score in [0, 1]. Clamped if out-of-range. */
  score: number
  /** Visual treatment. */
  variant?: 'inline' | 'corner' | 'stripe'
  /** Show numeric score after the band label. */
  showScore?: boolean
  /** Override the band label (default: "Low risk" / "Medium risk" / "High risk"). */
  label?: string
}

function formatScore(score: number) {
  const clamped = Math.max(0, Math.min(1, score))
  return clamped.toFixed(2)
}

export const RiskBadge = React.forwardRef<HTMLSpanElement, RiskBadgeProps>(
  ({ score, variant = 'inline', size, showScore = true, label, className, ...props }, ref) => {
    const band = bandForScore(score)
    const bandLabel = label ?? labelForBand[band]

    if (variant === 'stripe') {
      // Wrapper-form: render a slim vertical accent stripe on the left
      // edge of the parent (parent must be position: relative). Score
      // chip is rendered as a separate inline element at the top-right.
      return (
        <span
          ref={ref}
          aria-label={`${bandLabel}, score ${formatScore(score)}`}
          className={cn('contents', className)}
          {...props}
        >
          <span
            aria-hidden
            className={cn(
              'absolute left-0 top-0 bottom-0 w-[3px] rounded-l-ds-md',
              band === 'low' && 'bg-risk-low',
              band === 'med' && 'bg-risk-med',
              band === 'high' && 'bg-risk-high'
            )}
          />
          <span className={cn('absolute top-2 right-2', chipVariants({ band, size }))}>
            <span className={dotVariants({ band })} />
            <span>{bandLabel}</span>
            {showScore && (
              <span className="text-fg-tertiary tracking-normal">{formatScore(score)}</span>
            )}
          </span>
        </span>
      )
    }

    if (variant === 'corner') {
      return (
        <span
          ref={ref}
          aria-label={`${bandLabel}, score ${formatScore(score)}`}
          className={cn('absolute top-2 right-2', chipVariants({ band, size }), className)}
          {...props}
        >
          <span className={dotVariants({ band })} />
          <span>{bandLabel}</span>
          {showScore && (
            <span className="text-fg-tertiary tracking-normal">{formatScore(score)}</span>
          )}
        </span>
      )
    }

    return (
      <span
        ref={ref}
        aria-label={`${bandLabel}, score ${formatScore(score)}`}
        className={cn(chipVariants({ band, size }), className)}
        {...props}
      >
        <span className={dotVariants({ band })} />
        <span>{bandLabel}</span>
        {showScore && (
          <span className="text-fg-tertiary tracking-normal">{formatScore(score)}</span>
        )}
      </span>
    )
  }
)
RiskBadge.displayName = 'RiskBadge'
