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
            opacity: 0.4,
          }}
        />
      ))}
    </div>
  )
}

interface StatCardProps {
  label: string
  value: string | number
  delta?: number
  deltaLabel?: string
  color?: 'blue' | 'emerald' | 'amber' | 'violet' | 'teal' | 'rose'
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
  const accent =
    cardAccent ||
    ({
      blue: 'var(--accent-blue)',
      emerald: 'var(--accent-green)',
      amber: 'var(--accent-amber)',
      violet: 'var(--accent-purple)',
      teal: '#06b6d4',
      rose: 'var(--accent-red)',
    }[color] || 'var(--accent-blue)')

  const defaultSpark = sparkData ?? [40, 55, 48, 65, 58, 72, 80, 100]
  const isPositive = delta !== undefined && delta >= 0

  return (
    <div
      className={clsx('stat-card kpi-card', className)}
      style={{ ['--card-accent' as string]: accent }}
    >
      <span className="stat-card-label kpi-label">{label}</span>
      <div className="stat-card-value kpi-value">{value}</div>
      {delta !== undefined && (
        <div className={clsx('stat-card-delta kpi-delta', isPositive ? 'positive' : 'negative')}>
          <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
            {isPositive
              ? <polyline points="18 15 12 9 6 15" />
              : <polyline points="6 9 12 15 18 9" />}
          </svg>
          <span>{Math.abs(delta)}%</span>
          {deltaLabel ? <span className="stat-card-delta-label">{deltaLabel}</span> : null}
        </div>
      )}
      <div className="stat-card-spark kpi-sparkline z-0">
        <MiniSparkline data={defaultSpark} color={accent} />
      </div>
    </div>
  )
}

interface CardProps {
  title?: React.ReactNode
  subtitle?: string
  children: React.ReactNode
  className?: string
  headerAction?: React.ReactNode
  noPadding?: boolean
  style?: React.CSSProperties
}

export const Card: React.FC<CardProps> = ({
  title,
  subtitle,
  children,
  className,
  headerAction,
  noPadding = false,
  style,
}) => {
  return (
    <div
      className={clsx(
        'card rounded-[var(--radius-lg)] overflow-hidden transition-all duration-200',
        className
      )}
      style={style}
    >
      {title && (
        <div className="card-head flex items-center justify-between p-[14px_18px]">
          <div>
            <span className="card-title text-[13px] font-[600] flex items-center gap-[8px]">
              {title}
            </span>
            {subtitle && <p className="text-[11px] text-[var(--text-tertiary)] mt-[4px]">{subtitle}</p>}
          </div>
          {headerAction}
        </div>
      )}
      <div className={clsx(noPadding ? 'card-body-0' : 'card-body p-[20px_24px]')}>{children}</div>
    </div>
  )
}

interface BadgeProps {
  children: React.ReactNode
  variant?: 'blue' | 'green' | 'amber' | 'red' | 'purple' | 'cyan' | 'plain'
  className?: string
}

export const Badge: React.FC<BadgeProps> = ({ children, variant = 'blue', className }) => {
  const variants = {
    blue: 'bg-[var(--accent-blue-lt)] text-[var(--accent-blue)]',
    green: 'bg-[var(--accent-green-lt)] text-[var(--accent-green)]',
    amber: 'bg-[var(--accent-amber-lt)] text-[var(--accent-amber)]',
    red: 'bg-[var(--accent-red-lt)] text-[var(--accent-red)]',
    purple: 'bg-[var(--accent-purple-lt)] text-[var(--accent-purple)]',
    cyan: 'bg-[rgba(6,182,212,0.12)] text-[#06b6d4]',
    plain: 'bg-[var(--bg-surface-3)] text-[var(--text-tertiary)]',
  }

  return (
    <span
      className={clsx(
        'inline-flex items-center gap-[4px] px-[8px] py-[2px] rounded-full',
        'text-[11px] font-[500] tracking-[0.4px] uppercase whitespace-nowrap font-sans',
        variants[variant],
        className
      )}
    >
      {children}
    </span>
  )
}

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

export const Skeleton: React.FC<{ className?: string }> = ({ className }) => {
  return (
    <div className={clsx('bg-[var(--bg-surface)] rounded animate-pulse', className || 'h-10 w-full')} />
  )
}

export const Divider: React.FC<{ className?: string }> = ({ className }) => {
  return <div className={clsx('h-px bg-[var(--border-subtle)] my-[16px]', className)} />
}

interface EmptyStateProps {
  title: string
  description?: string
  icon?: React.ReactNode
  action?: React.ReactNode
}

export const EmptyState: React.FC<EmptyStateProps> = ({ title, description, icon, action }) => {
  return (
    <div className="empty-state-ui">
      {icon ? (
        <div className="empty-state-ui-icon empty-state-icon-wrap">{icon}</div>
      ) : (
        <div className="empty-state-ui-icon empty-state-icon-wrap">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
            <path d="M13 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z" />
            <polyline points="13 2 13 9 20 9" />
          </svg>
        </div>
      )}
      <p className="empty-state-ui-title empty-state-title">{title}</p>
      {description && <p className="empty-state-ui-desc empty-state-sub">{description}</p>}
      {action && <div className="mt-1">{action}</div>}
    </div>
  )
}
