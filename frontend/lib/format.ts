/** Format numbers for dashboard / finance display */

export function formatCurrencyUsd(value: number, compact = true): string {
  if (value === undefined || value === null || Number.isNaN(value)) return '—'
  if (compact && Math.abs(value) >= 1_000_000) {
    return `$${(value / 1_000_000).toFixed(1)}M`
  }
  if (compact && Math.abs(value) >= 1_000) {
    return `$${(value / 1_000).toFixed(1)}K`
  }
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: 0,
  }).format(value)
}

export function formatThousands(n: number): string {
  if (n === undefined || n === null || Number.isNaN(n)) return '—'
  return new Intl.NumberFormat('en-US').format(Math.round(n))
}

/** Backend stores agent_accuracy as 0–1 or already as percent */
export function formatAgentAccuracy(ratioOrPercent: number): string {
  if (ratioOrPercent === undefined || ratioOrPercent === null || Number.isNaN(ratioOrPercent)) {
    return '—'
  }
  const p = ratioOrPercent <= 1 ? ratioOrPercent * 100 : ratioOrPercent
  return `${p.toFixed(1)}%`
}
