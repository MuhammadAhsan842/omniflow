'use client'

import React, { useEffect, useState } from 'react'
import { AppLayout } from '@/components/Layout'
import { StatCard, Card, Badge, Button, EmptyState } from '@/components/UIComponents'
import { apiClient } from '@/services/apiClient'
import { formatCurrencyUsd, formatThousands } from '@/lib/format'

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
            Revenue, collection, and invoice ledger for your tenant.
            {loading ? ' · Loading…' : ''}
          </p>
        </div>
        <div className="flex gap-2 shrink-0">
          <Button variant="ghost">Export</Button>
          <Button variant="primary">+ New invoice</Button>
        </div>
      </div>

      {error ? <p className="text-[12px] text-red-400 mb-4">{error}</p> : null}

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
    </AppLayout>
  )
}
