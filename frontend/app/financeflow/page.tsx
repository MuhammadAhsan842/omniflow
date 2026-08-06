'use client'

import React, { useEffect, useState } from 'react'
import { AppLayout } from '@/components/Layout'
import { StatCard, Card, Badge, Button, EmptyState } from '@/components/UIComponents'
import { apiClient } from '@/services/apiClient'
import { formatCurrencyUsd, formatThousands } from '@/lib/format'
import { AnalyticsDashboard } from '@/components/analytics/AnalyticsDashboard'

type InvoiceRow = {
  id: string
  invoice_number?: string
  amount?: number
  client_name?: string
  client_email?: string
  status?: string
  due_date?: string | null
  issue_date?: string | null
  description?: string | null
  created_at?: string | null
}

type FinanceMetrics = {
  total_invoices?: number
  total_revenue?: number
  paid_amount?: number
  outstanding_amount?: number
  overdue_invoices?: number
  collection_rate?: number
}

function statusVariant(st: string | undefined): 'green' | 'amber' | 'blue' | 'purple' | 'cyan' {
  const s = (st || '').toLowerCase()
  if (s === 'paid') return 'green'
  if (s === 'overdue' || s === 'cancelled') return 'purple'
  if (s === 'sent' || s === 'viewed') return 'blue'
  if (s === 'draft') return 'cyan'
  return 'amber'
}

export default function FinanceFlowPage() {
  const [m, setM] = useState<FinanceMetrics | null>(null)
  const [invoices, setInvoices] = useState<InvoiceRow[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [tab, setTab] = useState<'overview' | 'analytics'>('overview')

  useEffect(() => {
    let mounted = true
    ;(async () => {
      setLoading(true)
      setError(null)
      try {
        const [fm, inv] = await Promise.all([
          apiClient.getFinanceMetrics().catch(() => null),
          apiClient.listInvoices(1, 100).catch(() => []),
        ])
        if (!mounted) return
        if (fm && typeof fm === 'object') setM(fm as FinanceMetrics)
        setInvoices(Array.isArray(inv) ? (inv as InvoiceRow[]) : [])
      } catch (e) {
        if (mounted) setError(e instanceof Error ? e.message : 'Failed to load FinanceFlow data')
      } finally {
        if (mounted) setLoading(false)
      }
    })()
    return () => {
      mounted = false
    }
  }, [])

  const revenue = m?.total_revenue ?? 0
  const invCount = m?.total_invoices ?? invoices.length
  const outstanding = m?.outstanding_amount ?? 0
  const overdue = m?.overdue_invoices ?? 0
  const coll = m?.collection_rate

  return (
    <AppLayout>
      <div className="page-header !mb-6">
        <div>
          <h1 className="page-title">FinanceFlow</h1>
          <p className="page-subtitle">
            {loading ? <span className="skeleton-text w-[240px]" /> : 'Revenue, collections, and your full invoice ledger.'}
          </p>
        </div>
        <div className="flex gap-2 shrink-0">
          <Button variant="ghost">Export</Button>
          <Button variant="primary">+ New invoice</Button>
        </div>
      </div>

      <div className="tabs">
        <button
          type="button"
          className={tab === 'overview' ? 'tab-btn active' : 'tab-btn'}
          onClick={() => setTab('overview')}
        >
          Overview
        </button>
        <button
          type="button"
          className={tab === 'analytics' ? 'tab-btn active' : 'tab-btn'}
          onClick={() => setTab('analytics')}
        >
          Analytics
        </button>
      </div>

      {tab === 'analytics' && (
        <div className="light bg-surface-0 text-fg-primary rounded-[var(--radius-lg)] overflow-hidden border border-line">
          <AnalyticsDashboard />
        </div>
      )}

      {tab === 'overview' && (
        <>
      {error ? <p className="text-[12px] text-red-400 mb-4">{error}</p> : null}

      {overdue > 0 && (
        <div className="alert-banner warning mb-6">
          <svg className="alert-icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
          <div>
            <div className="alert-title">{formatThousands(overdue)} overdue invoice{overdue !== 1 ? 's' : ''}</div>
            <div className="alert-sub">Review invoices past their due date and take action.</div>
          </div>
        </div>
      )}

      <div className="stats-row grid grid-cols-[repeat(auto-fill,minmax(200px,1fr))] gap-[12px] mb-[20px]">
        <StatCard label="Total revenue (invoices)" value={formatCurrencyUsd(revenue)} color="emerald" />
        <StatCard label="Invoices" value={formatThousands(invCount)} color="blue" />
        <StatCard label="Outstanding" value={formatCurrencyUsd(outstanding)} color="amber" />
        <StatCard label="Overdue count" value={formatThousands(overdue)} color="violet" />
        <StatCard
          label="Collection rate"
          value={typeof coll === 'number' ? `${Math.round(coll * 10) / 10}%` : '—'}
          color="teal"
        />
      </div>

      {(() => {
        const needsAttention = invoices
          .filter((inv) => {
            const s = (inv.status || '').toLowerCase()
            return s === 'overdue' || s === 'sent' || s === 'viewed' || s === 'pending'
          })
          .sort((a, b) => (b.amount ?? 0) - (a.amount ?? 0))
          .slice(0, 5)
        if (needsAttention.length === 0) return null
        return (
          <Card
            title={
              <>
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="var(--accent-amber)" strokeWidth="2" className="shrink-0"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
                Needs your attention
              </>
            }
            headerAction={<span className="status-badge partial">{needsAttention.length} flagged</span>}
            noPadding
            className="mb-6"
          >
            {needsAttention.map((inv) => (
              <div key={inv.id} className="cfo-flag-row">
                <div className="cfo-company">{inv.client_name || inv.client_email || inv.invoice_number || 'Invoice'}</div>
                <div className="cfo-detail">{inv.invoice_number || '—'}</div>
                <div className="cfo-deal" style={{ color: 'var(--accent-green)', fontWeight: 700 }}>{formatCurrencyUsd(inv.amount ?? 0, false)}</div>
                <Badge variant={statusVariant(inv.status)}>{inv.status ?? '—'}</Badge>
              </div>
            ))}
          </Card>
        )
      })()}

      <Card title="Invoices" headerAction={<Badge variant="green">{invoices.length} rows</Badge>} noPadding>
        <div className="overflow-x-auto max-h-[420px] overflow-y-auto">
          {invoices.length === 0 ? (
            <EmptyState
              title="No invoices yet"
              description="Issued invoices will appear here with status, amounts, and due dates."
            />
          ) : (
            <table className="tbl w-full border-collapse">
              <thead className="bg-bg-raised sticky top-0">
                <tr>
                  <th>Invoice #</th>
                  <th>Client</th>
                  <th>Amount</th>
                  <th>Status</th>
                  <th>Due</th>
                  <th>Description</th>
                </tr>
              </thead>
              <tbody>
                {invoices.map((inv) => (
                  <tr key={inv.id}>
                    <td className="mono">{inv.invoice_number || inv.id}</td>
                    <td>{inv.client_name || inv.client_email || '—'}</td>
                    <td className="mono text-emerald-400">{formatCurrencyUsd(inv.amount ?? 0, false)}</td>
                    <td>
                      <Badge variant={statusVariant(inv.status)}>{inv.status ?? '—'}</Badge>
                    </td>
                    <td className="mono text-[10px]">{inv.due_date ? inv.due_date.slice(0, 10) : '—'}</td>
                    <td className="text-[11px] text-txt-muted max-w-[200px] truncate" title={inv.description || ''}>
                      {inv.description || '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </Card>
        </>
      )}
    </AppLayout>
  )
}
