/**
 * Reusable UI Components
 */
'use client'

import React from 'react'
import clsx from 'clsx'

function MiniSparkline({ data, color }: { data: number[]; color: string }) {
  const max = Math.max(...data, 1)
  return (
    <div className="flex items-end gap-0.5 h-full px-1 pb-1">
      {data.map((v, i) => (
        <div
          key={i}
          className="flex-1 rounded-sm min-h-[2px] transition-opacity"
          style={{
            transitionDuration: 'var(--duration-fast)',
            height: `${Math.max(8, (v / max) * 100)}%`,
            background: color,
            opacity: 0.65,
          }}
        />
      ))}
    </div>
  )
}

// ============================================
// STAT CARD
// ============================================
interface StatCardProps {
  label: string
  value: string | number
  delta?: number
  deltaLabel?: string
  color?: 'blue' | 'emerald' | 'amber' | 'violet' | 'teal' | 'rose'
  /** Optional accent line color (CSS color); overrides color preset when set */
  cardAccent?: string
  icon?: React.ReactNode
  sparkData?: number[]
  className?: string
}

export const StatCard: React.FC<StatCardProps> = ({
  label,
  value,
  delta,
  deltaLabel = 'vs prior 30 days',
  color = 'blue',
  cardAccent,
  icon,
  sparkData,
  className,
}) => {
  const isPositive = delta !== undefined && delta >= 0
  const accent =
    cardAccent ||
    ({
      blue: 'var(--accent-blue)',
      emerald: 'var(--accent-green)',
      amber: 'var(--accent-amber)',
      violet: 'var(--accent-purple)',
      teal: 'var(--teal)',
      rose: 'var(--accent-red)',
    }[color] || 'var(--accent-blue)')

  const defaultSpark = sparkData ?? [40, 55, 48, 65, 58, 72, 80, 100]

  return (
    <div
      className={clsx(`stat-card c-${color}`, className)}
      style={{ ['--card-accent' as string]: accent }}
    >
      <div className="flex items-start justify-between gap-2 relative z-[1]">
        <span className="stat-card-label">{label}</span>
        {icon ? <div className="text-txt-muted opacity-80 [&>svg]:w-4 [&>svg]:h-4">{icon}</div> : null}
      </div>
      <div className="stat-card-value relative z-[1]">{value}</div>
      {delta !== undefined && (
        <div className={clsx('stat-card-delta relative z-[1]', isPositive ? 'positive' : 'negative')}>
          <span>{isPositive ? '↑' : '↓'}</span>
          <span>{Math.abs(delta)}%</span>
          {deltaLabel ? <span className="stat-card-delta-label">{deltaLabel}</span> : null}
        </div>
      )}
      <div className="stat-card-spark z-0">
        <MiniSparkline data={defaultSpark} color={accent} />
      </div>
    </div>
  )
}

// ============================================
// CARD
// ============================================
interface CardProps {
  title?: React.ReactNode
  subtitle?: string
  children: React.ReactNode
  className?: string
  headerAction?: React.ReactNode
  noPadding?: boolean
}

export const Card: React.FC<CardProps> = ({
  title,
  subtitle,
  children,
  className,
  headerAction,
  noPadding = false,
}) => {
  return (
    <div
      className={clsx(
        'card bg-bg-surface border border-line rounded-[var(--radius-lg)] overflow-hidden transition-colors duration-180 hover:border-line-bright',
        className
      )}
    >
      {title && (
        <div className="card-head flex items-center justify-between p-[14px_18px] border-b border-line">
          <div>
            <span className="card-title text-[13px] font-[600] text-txt-primary flex items-center gap-[8px]">
              {title}
            </span>
            {subtitle && <p className="text-[11px] text-txt-muted mt-[4px]">{subtitle}</p>}
          </div>
          {headerAction}
        </div>
      )}
      <div className={clsx(noPadding ? 'card-body-0' : 'card-body p-[18px]')}>{children}</div>
    </div>
  )
}

// ============================================
// BADGE / TAG
// ============================================
interface BadgeProps {
  children: React.ReactNode
  variant?: 'blue' | 'green' | 'amber' | 'red' | 'purple' | 'cyan' | 'plain'
  className?: string
}

export const Badge: React.FC<BadgeProps> = ({ children, variant = 'blue', className }) => {
  const variants = {
    blue: 'bg-[rgba(59,130,246,0.12)] text-[#3b82f6] border border-[rgba(59,130,246,0.2)]',
    green: 'bg-[rgba(16,185,129,0.12)] text-[#10b981] border border-[rgba(16,185,129,0.2)]',
    amber: 'bg-[rgba(245,158,11,0.12)] text-[#f59e0b] border border-[rgba(245,158,11,0.2)]',
    red: 'bg-[rgba(244,63,94,0.12)] text-[#f43f5e] border border-[rgba(244,63,94,0.2)]',
    purple: 'bg-[rgba(139,92,246,0.12)] text-[#8b5cf6] border border-[rgba(139,92,246,0.2)]',
    cyan: 'bg-[rgba(20,184,166,0.12)] text-[#14b8a6] border border-[rgba(20,184,166,0.2)]',
    plain: 'bg-bg-overlay text-txt-secondary border border-line',
  }

  return (
    <span
      className={clsx(
        'inline-flex items-center gap-[4px] px-[9px] py-[2px] rounded-[20px]',
        'text-[10.5px] font-[500] tracking-[0.1px] whitespace-nowrap font-sans',
        variants[variant],
        className
      )}
    >
      {children}
    </span>
  )
}

// ============================================
// BUTTON
// ============================================
interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger'
  size?: 'sm' | 'md' | 'lg'
  icon?: React.ReactNode
}

export const Button: React.FC<ButtonProps> = ({
  children,
  variant = 'primary',
  size = 'md',
  icon,
  className,
  disabled,
  ...props
}) => {
  const variantClass =
    variant === 'primary'
      ? 'btn-primary-of'
      : variant === 'secondary'
        ? 'btn-secondary-of'
        : variant === 'danger'
          ? 'btn-danger-of'
          : 'btn-ghost-of'

  const sizeClass = size === 'sm' ? 'btn-sm-of' : size === 'lg' ? 'btn-lg-of' : ''

  return (
    <button
      type="button"
      disabled={disabled}
      className={clsx('btn', variantClass, sizeClass, className)}
      {...props}
    >
      {icon && <span className="flex-shrink-0 [&>svg]:w-[14px] [&>svg]:h-[14px]">{icon}</span>}
      {children}
    </button>
  )
}

// ============================================
// LOADING SKELETON
// ============================================
export const Skeleton: React.FC<{ className?: string }> = ({ className }) => {
  return (
    <div className={clsx('bg-bg-raised rounded animate-pulse', className || 'h-10 w-full')} />
  )
}

// ============================================
// DIVIDER
// ============================================
export const Divider: React.FC<{ className?: string }> = ({ className }) => {
  return <div className={clsx('h-px bg-line my-[16px]', className)} />
}

// ============================================
// EMPTY STATE
// ============================================
interface EmptyStateProps {
  title: string
  description?: string
  icon?: React.ReactNode
  action?: React.ReactNode
}

export const EmptyState: React.FC<EmptyStateProps> = ({ title, description, icon, action }) => {
  return (
    <div className="empty-state-ui">
      {icon && <div className="empty-state-ui-icon">{icon}</div>}
      <p className="empty-state-ui-title">{title}</p>
      {description && <p className="empty-state-ui-desc">{description}</p>}
      {action && <div className="mt-1">{action}</div>}
    </div>
  )
}
