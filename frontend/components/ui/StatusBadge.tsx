/**
 * StatusBadge — Design System v1.0
 *
 * Run / step state pill. The five canonical states match the
 * --status-* tokens defined in design-tokens.css. Each carries a
 * default human label and an indicator dot; consumers can override
 * the label or hide the dot.
 *
 * Pulses on `pending` and `needs-review` to draw the eye (principle
 * #5: "Human-in-the-loop is a feature, not a friction").
 */
'use client'

import * as React from 'react'
import { cva, type VariantProps } from 'class-variance-authority'

import { cn } from '@/lib/cn'

export type StatusKind = 'success' | 'pending' | 'needs-review' | 'error' | 'stub'

const defaultLabel: Record<StatusKind, string> = {
  success: 'Success',
  pending: 'Running',
  'needs-review': 'Needs review',
  error: 'Failed',
  stub: 'Stubbed',
}

const chipVariants = cva(
  [
    'inline-flex items-center gap-1.5 select-none font-medium tabular-nums',
    'rounded-pill border whitespace-nowrap',
    'transition-colors duration-ds-fast ease-ds-out',
  ].join(' '),
  {
    variants: {
      status: {
        success: 'bg-status-success-muted text-status-success border-status-success/25',
        pending: 'bg-status-pending-muted text-status-pending border-status-pending/25',
        'needs-review':
          'bg-status-needs-review-muted text-status-needs-review border-status-needs-review/30',
        error: 'bg-status-error-muted text-status-error border-status-error/30',
        stub: 'bg-status-stub-muted text-status-stub border-status-stub/25',
      },
      size: {
        sm: 'h-[20px] px-2 text-ds-xs tracking-wide',
        md: 'h-[24px] px-2.5 text-ds-sm tracking-wide',
      },
    },
    defaultVariants: { status: 'success', size: 'sm' },
  }
)

const dotVariants = cva('h-1.5 w-1.5 rounded-pill shrink-0', {
  variants: {
    status: {
      success: 'bg-status-success',
      pending: 'bg-status-pending animate-pulse',
      'needs-review': 'bg-status-needs-review animate-pulse',
      error: 'bg-status-error',
      stub: 'bg-status-stub',
    },
  },
  defaultVariants: { status: 'success' },
})

export interface StatusBadgeProps
  extends Omit<React.HTMLAttributes<HTMLSpanElement>, 'children'>,
    Pick<VariantProps<typeof chipVariants>, 'size'> {
  status: StatusKind
  label?: string
  /** Hide the indicator dot (use when paired with an icon column). */
  hideIndicator?: boolean
}

export const StatusBadge = React.forwardRef<HTMLSpanElement, StatusBadgeProps>(
  ({ status, size, label, hideIndicator = false, className, ...props }, ref) => {
    const text = label ?? defaultLabel[status]
    return (
      <span
        ref={ref}
        role="status"
        className={cn(chipVariants({ status, size }), className)}
        {...props}
      >
        {!hideIndicator && <span aria-hidden className={dotVariants({ status })} />}
        <span>{text}</span>
      </span>
    )
  }
)
StatusBadge.displayName = 'StatusBadge'
