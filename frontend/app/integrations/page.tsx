'use client'

import React, { useEffect, useMemo, useState } from 'react'
import clsx from 'clsx'
import { AppLayout } from '@/components/Layout'
import { StatCard, Button, Card, Badge } from '@/components/UIComponents'
import { apiClient } from '@/services/apiClient'

type ConnectorStatus = 'connected' | 'degraded' | 'off'

export type CatalogConnector = {
  id: string
  icon: string
  name: string
  category: string
  status: ConnectorStatus
  detail: string
  latency_ms?: number | null
}

type CatalogPayload = {
  generated_at?: string
  summary?: { total?: number; connected?: number; degraded?: number; off?: number }
  connectors?: CatalogConnector[]
  notes?: string
}

type CrmProbe = {
  provider?: string
  display_name?: string
  ok?: boolean
  latency_ms?: number
  stub?: boolean
  error?: string
}

function statusPillLabel(s: ConnectorStatus): string {
  if (s === 'connected') return 'Connected'
  if (s === 'degraded') return 'Setup'
  return 'Not configured'
}

function isCatalogPayload(x: unknown): x is CatalogPayload {
  return typeof x === 'object' && x !== null && Array.isArray((x as CatalogPayload).connectors)
}

export default function IntegrationsPage() {
  const [catalog, setCatalog] = useState<CatalogPayload | null>(null)
  const [health, setHealth] = useState<Record<string, unknown> | null>(null)
  const [caps, setCaps] = useState<Record<string, unknown> | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let mounted = true
    ;(async () => {
      setLoading(true)
      setError(null)
      try {
        const [catRaw, h, c] = await Promise.all([
          apiClient.getIntegrationsCatalog().catch(() => null),
          apiClient.getIntegrationsHealth().catch(() => null),
          apiClient.getIntegrationsCapabilities().catch(() => null),
        ])
        if (!mounted) return
        setCatalog(isCatalogPayload(catRaw) ? catRaw : null)
        setHealth(h && typeof h === 'object' ? h : null)
        setCaps(c && typeof c === 'object' ? c : null)
      } catch (e) {
        if (mounted) setError(e instanceof Error ? e.message : 'Failed to load integrations')
      } finally {
        if (mounted) setLoading(false)
      }
    })()
    return () => {
      mounted = false
    }
  }, [])

  const crm = health?.crm_providers
  const crmList = Array.isArray(crm) ? crm : []

  const summary = catalog?.summary

  const connectors = useMemo(() => catalog?.connectors ?? [], [catalog])

  return (
    <AppLayout>
      <div className="mb-[22px] flex items-start justify-between flex-wrap gap-[12px]">
        <div>
          <h2 className="text-[19px] font-[700] text-txt-primary mb-[3px]">Integrations</h2>
          <p className="text-[12px] text-txt-secondary max-w-[640px]">
            Connect OmniFlow to the tools your team already uses. Status reflects live connection health.
            {loading ? ' · Loading…' : ''}
            {catalog?.generated_at ? (
              <>
                {' '}
                · Updated <span className="font-mono text-[11px]">{catalog.generated_at.slice(0, 19)}Z</span>
              </>
            ) : null}
          </p>
        </div>
        <Button variant="primary">+ Configure</Button>
      </div>

      {error ? <p className="text-[12px] text-red-400 mb-4">{error}</p> : null}

      {summary ? (
        <div className="stats-row grid grid-cols-[repeat(auto-fill,minmax(140px,1fr))] gap-[10px] mb-[18px]">
          <StatCard label="Catalog total" value={summary.total ?? '—'} color="blue" />
          <StatCard label="Connected" value={summary.connected ?? '—'} color="emerald" />
          <StatCard label="Setup / partial" value={summary.degraded ?? '—'} color="amber" />
          <StatCard label="Off" value={summary.off ?? '—'} color="violet" />
        </div>
      ) : null}

      <h3 className="text-[11px] font-semibold uppercase tracking-[0.8px] text-txt-muted mb-3">
        Enterprise connectors
      </h3>
      {connectors.length === 0 ? (
        <Card className="mb-6">
          <p className="text-[12px] text-txt-muted">
            No integrations available yet. Sign in and refresh to load your connector catalog.
          </p>
        </Card>
      ) : (
        <div className="intg-grid">
          {connectors.map((c) => (
            <div key={c.id} className="intg-card">
              <div className="intg-icon" aria-hidden>
                {c.icon}
              </div>
              <div className="intg-info">
                <div className="intg-name">{c.name}</div>
                <div className="intg-cat">{c.category}</div>
                <div className="intg-detail">
                  {c.detail}
                  {typeof c.latency_ms === 'number' ? ` · ${c.latency_ms} ms` : ''}
                </div>
              </div>
              <span className={clsx('intg-tag', c.status)}>{statusPillLabel(c.status)}</span>
            </div>
          ))}
        </div>
      )}

      {catalog?.notes ? (
        <p className="text-[10.5px] text-txt-muted mb-6 leading-relaxed max-w-[720px]">{catalog.notes}</p>
      ) : null}

      <div className="section-header" style={{marginBottom:'12px'}}>Infrastructure health</div>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-0 mb-5" style={{background:'var(--bg-surface)',border:'1px solid var(--border-subtle)',borderRadius:'var(--radius-lg)',overflow:'hidden'}}>
        {(() => {
          const dbOk = health?.database_reachable === true
          const slackOn = health?.slack_commands_configured === true
          const teamsOn = health?.teams_bridge_configured === true
          const dbLatency = typeof health?.database_latency_ms === 'number' ? health.database_latency_ms : null
          const infraRows: { dot: string; label: string; value: string; valueColor: string }[] = [
            { dot: dbOk ? 'var(--accent-green)' : 'var(--accent-red)', label: 'Database', value: dbOk ? 'Reachable' : 'Unreachable', valueColor: dbOk ? 'var(--accent-green)' : 'var(--accent-red)' },
            { dot: dbLatency != null ? 'var(--accent-green)' : 'var(--text-tertiary)', label: 'DB latency', value: dbLatency != null ? `${dbLatency} ms` : '--', valueColor: dbLatency != null ? 'var(--text-secondary)' : 'var(--text-tertiary)' },
            { dot: slackOn ? 'var(--accent-green)' : 'var(--accent-red)', label: 'Slack signing', value: slackOn ? 'On' : 'Off', valueColor: slackOn ? 'var(--accent-green)' : 'var(--accent-red)' },
            { dot: teamsOn ? 'var(--accent-green)' : 'var(--accent-red)', label: 'Teams bridge', value: teamsOn ? 'On' : 'Off', valueColor: teamsOn ? 'var(--accent-green)' : 'var(--accent-red)' },
          ]
          ;(crmList as CrmProbe[]).forEach((row) => {
            infraRows.push({
              dot: row.ok !== false && !row.error ? 'var(--accent-green)' : 'var(--accent-red)',
              label: row.display_name ?? row.provider ?? 'CRM',
              value: `${row.ok !== false && !row.error ? 'OK' : 'Error'}${typeof row.latency_ms === 'number' ? ` · ${row.latency_ms} ms` : ''}`,
              valueColor: row.ok !== false && !row.error ? 'var(--accent-green)' : 'var(--accent-red)',
            })
          })
          return infraRows.map((r, i) => (
            <div key={i} className="flex items-center gap-3 px-5" style={{height:'40px',borderBottom:'1px solid var(--border-subtle)'}}>
              <span className="inline-block w-[6px] h-[6px] rounded-full flex-shrink-0" style={{background:r.dot}}/>
              <span style={{fontSize:'12px',color:'var(--text-secondary)',flex:1}}>{r.label}</span>
              <span style={{fontSize:'12px',fontWeight:500,color:r.valueColor}}>{r.value}</span>
            </div>
          ))
        })()}
      </div>

      {caps && typeof caps === 'object' && 'slack_commands' in caps && (caps as Record<string,unknown>).slack_commands === false && (
        <div className="callout amber mb-5">Slack is not connected yet — contact your administrator to enable Slack notifications.</div>
      )}
    </AppLayout>
  )
}
