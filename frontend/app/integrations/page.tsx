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
            Live catalog from{' '}
            <code className="text-[11px] text-txt-muted">GET /api/v1/integrations/catalog</code>
            — environment checks plus HTTP probes where credentials exist. No secrets are exposed in the API
            response.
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
            No catalog payload. Ensure the API exposes{' '}
            <code className="text-[11px]">/integrations/catalog</code> and you are authenticated if required.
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

      <h3 className="text-[11px] font-semibold uppercase tracking-[0.8px] text-txt-muted mb-3">
        Bridge &amp; infrastructure
      </h3>
      <div className="stats-row grid grid-cols-[repeat(auto-fill,minmax(200px,1fr))] gap-[12px] mb-[20px]">
        <StatCard
          label="Database reachable"
          value={health?.database_reachable === true ? 'Yes' : health?.database_reachable === false ? 'No' : '—'}
          color="emerald"
        />
        <StatCard
          label="DB latency (ms)"
          value={typeof health?.database_latency_ms === 'number' ? String(health.database_latency_ms) : '—'}
          color="blue"
        />
        <StatCard
          label="Slack slash signing"
          value={health?.slack_commands_configured === true ? 'On' : 'Off'}
          color="violet"
        />
        <StatCard
          label="Teams bridge"
          value={health?.teams_bridge_configured === true ? 'On' : 'Off'}
          color="teal"
        />
        <StatCard label="CRM registry probes" value={String(crmList.length)} color="amber" />
      </div>

      <div className="g2 grid grid-cols-1 lg:grid-cols-2 gap-[14px] mb-[16px]">
        <Card title="Bridge capabilities" subtitle="Slack / Teams endpoints (JSON)" noPadding>
          <pre className="text-[10px] font-mono p-4 overflow-x-auto max-h-[240px] overflow-y-auto text-txt-secondary">
            {caps ? JSON.stringify(caps, null, 2) : loading ? '…' : '—'}
          </pre>
        </Card>
        <Card title="CRM provider health" subtitle="From build_registry() probes" noPadding>
          <div className="overflow-x-auto max-h-[240px] overflow-y-auto p-2">
            {crmList.length === 0 ? (
              <div className="p-4 text-[12px] text-txt-muted text-center">No CRM rows.</div>
            ) : (
              <ul className="space-y-2">
                {(crmList as CrmProbe[]).map((row, i) => (
                  <li
                    key={i}
                    className="text-[10.5px] font-mono text-txt-secondary border border-line rounded-md p-2 bg-bg-base"
                  >
                    <span className="text-txt-primary font-sans font-semibold text-[11px]">
                      {row.display_name ?? row.provider ?? 'CRM'}
                    </span>{' '}
                    <Badge variant={row.ok !== false && !row.error ? 'green' : 'plain'}>
                      {row.ok !== false && !row.error ? 'OK' : 'Check'}
                    </Badge>
                    <div className="mt-1 break-all opacity-90">{JSON.stringify(row)}</div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </Card>
      </div>
    </AppLayout>
  )
}
