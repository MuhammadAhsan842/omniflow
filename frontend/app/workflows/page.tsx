'use client'

import React, { useEffect, useMemo, useState } from 'react'
import { AppLayout } from '@/components/Layout'
import { Badge, Button, EmptyState } from '@/components/UIComponents'
import { apiClient } from '@/services/apiClient'
import { useNotification } from '@/hooks'

type WfItem = {
  id: string
  name?: string
  workflow_type?: string
  status?: string
  current_step?: number
  triggered_at?: string | null
  completed_at?: string | null
  error_message?: string | null
}

type OmniDef = { id?: string; slug?: string; version?: number; changelog?: string | null; created_at?: string | null }

export default function WorkflowsPage() {
  const { notify } = useNotification()
  const [tab, setTab] = useState('wf-all')
  const [wfType, setWfType] = useState('custom')
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(true)
  const [classic, setClassic] = useState<WfItem[]>([])
  const [omni, setOmni] = useState<OmniDef[]>([])
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let mounted = true
    ;(async () => {
      setLoading(true)
      setError(null)
      try {
        const [rec, cat] = await Promise.all([
          apiClient.getWorkflowsRecent(60).catch(() => ({ items: [] })),
          apiClient.getOmniDefinitionsCatalog().catch(() => ({ items: [] })),
        ])
        if (!mounted) return
        const ci = rec && typeof rec === 'object' && 'items' in rec ? (rec as { items?: unknown }).items : []
        const oi = cat && typeof cat === 'object' && 'items' in cat ? (cat as { items?: unknown }).items : []
        setClassic(Array.isArray(ci) ? (ci as WfItem[]) : [])
        setOmni(Array.isArray(oi) ? (oi as OmniDef[]) : [])
      } catch (e) {
        if (mounted) setError(e instanceof Error ? e.message : 'Failed to load workflows')
      } finally {
        if (mounted) setLoading(false)
      }
    })()
    return () => {
      mounted = false
    }
  }, [])

  const filteredClassic = useMemo(() => {
    if (tab === 'wf-all') return classic
    const map: Record<string, string[]> = {
      'wf-sales': ['deal_closure', 'custom'],
      'wf-finance': ['invoice_approval', 'payment_approval'],
      'wf-hr': ['hiring'],
      'wf-marketing': ['campaign_launch'],
      'wf-cross': ['custom'],
    }
    const types = map[tab]
    if (!types) return classic
    return classic.filter((w) => types.includes(String(w.workflow_type || '').toLowerCase()))
  }, [classic, tab])

  const trigger = async () => {
    setBusy(true)
    try {
      const res = await apiClient.triggerWorkflow({
        workflow_type: wfType,
        input_data: { source: 'ui', ts: new Date().toISOString() },
        approval_required: false,
      })
      notify('Workflow', `Started ${(res as { workflow_id?: string }).workflow_id ?? 'workflow'}`, 'info')
      const rec = await apiClient.getWorkflowsRecent(60)
      const ci = rec && typeof rec === 'object' && 'items' in rec ? (rec as { items?: WfItem[] }).items : []
      setClassic(Array.isArray(ci) ? ci : [])
    } catch (e) {
      console.error(e)
      notify('Workflow', 'Could not trigger workflow', 'error')
    } finally {
      setBusy(false)
    }
  }

  const tabLabels: [string, string][] = [
    ['wf-all', `All (${classic.length})`],
    ['wf-sales', 'Sales'],
    ['wf-finance', 'Finance'],
    ['wf-hr', 'HR'],
    ['wf-marketing', 'Marketing'],
    ['wf-cross', 'Cross-Module'],
  ]

  return (
    <AppLayout>
      <div className="page-header !mb-6">
        <div>
          <h1 className="page-title">Automation workflows</h1>
          <p className="text-[12px] text-txt-secondary">
            Classic runs and Omni definitions for your tenant.
            {loading ? ' · Loading…' : ''}
          </p>
        </div>
        <div className="flex flex-col items-end gap-2">
          <div className="filter-group justify-end">
            {(
              [
                'hiring',
                'invoice_approval',
                'payment_approval',
                'deal_closure',
                'campaign_launch',
                'custom',
              ] as const
            ).map((t) => (
              <button
                key={t}
                type="button"
                className={`filter-pill ${wfType === t ? 'active' : ''}`}
                onClick={() => setWfType(t)}
              >
                {t.replace(/_/g, ' ')}
              </button>
            ))}
          </div>
          <Button variant="primary" disabled={busy} onClick={trigger}>
            {busy ? 'Triggering…' : 'Trigger workflow'}
          </Button>
        </div>
      </div>

      {error ? <p className="text-[12px] text-red-400 mb-4">{error}</p> : null}

      <div className="tabs">
        {tabLabels.map(([id, label]) => (
          <button
            key={id}
            type="button"
            className={`tab-btn ${tab === id ? 'active' : ''}`}
            onClick={() => setTab(id)}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="tab-content active">
        <div className="mb-4 text-[12px] text-txt-secondary">
          Omni definitions in catalog: <span className="font-medium text-txt-primary">{omni.length}</span>
        </div>
        {omni.length > 0 ? (
          <div className="wf-card mb-4">
            <div className="wf-card-title">
              Omni platform definitions <Badge variant="purple">catalog</Badge>
            </div>
            <div className="overflow-x-auto">
              <table className="tbl w-full border-collapse text-[11px]">
                <thead className="bg-bg-raised">
                  <tr>
                    <th>Slug</th>
                    <th>Version</th>
                    <th>Changelog</th>
                  </tr>
                </thead>
                <tbody>
                  {omni.map((d) => (
                    <tr key={d.id || `${d.slug}-${d.version}`}>
                      <td className="font-mono">{d.slug}</td>
                      <td>{d.version}</td>
                      <td className="text-txt-muted">{d.changelog || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        ) : null}

        <div className="wf-card">
          <div className="wf-card-title">
            Classic workflows <Badge variant="blue">{filteredClassic.length} in view</Badge>
          </div>
          <div className="overflow-x-auto max-h-[480px] overflow-y-auto">
            {filteredClassic.length === 0 ? (
              <EmptyState
                title="No workflows in this view"
                description="Try another category tab, or trigger a new run with the controls above."
              />
            ) : (
              <table className="tbl w-full border-collapse text-[11px]">
                <thead className="bg-bg-raised sticky top-0">
                  <tr>
                    <th>Name</th>
                    <th>Type</th>
                    <th>Status</th>
                    <th>Step</th>
                    <th>Triggered</th>
                    <th>Error</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredClassic.map((w) => (
                    <tr key={w.id}>
                      <td className="font-[500]">{w.name || w.id}</td>
                      <td className="mono">{w.workflow_type ?? '—'}</td>
                      <td>
                        <Badge variant="blue">{w.status ?? '—'}</Badge>
                      </td>
                      <td className="mono">{w.current_step ?? '—'}</td>
                      <td className="mono text-[10px]">{w.triggered_at ? w.triggered_at.slice(0, 19) : '—'}</td>
                      <td className="text-red-400 max-w-[180px] truncate" title={w.error_message || ''}>
                        {w.error_message || '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      </div>
    </AppLayout>
  )
}
