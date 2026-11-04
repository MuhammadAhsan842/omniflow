'use client'

import React, { useEffect, useState } from 'react'
import { AppLayout } from '@/components/Layout'
import { Card, EmptyState } from '@/components/UIComponents'
import { apiClient } from '@/services/apiClient'

type Supplier = {
  id: string
  name: string
  region?: string
  licence_status?: string
  prior_violations?: number
  doc_completeness?: number
  notes?: string
}

export default function SuppliersPage() {
  const [rows, setRows] = useState<Supplier[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let mounted = true
    ;(async () => {
      try {
        const data = await apiClient.listPurelensSuppliers()
        if (mounted) setRows(Array.isArray(data) ? data : [])
      } catch (e) {
        if (mounted) setError(e instanceof Error ? e.message : 'Failed to load suppliers')
      } finally {
        if (mounted) setLoading(false)
      }
    })()
    return () => {
      mounted = false
    }
  }, [])

  return (
    <AppLayout>
      <div className="p-6 max-w-3xl mx-auto space-y-4">
        <h1 className="text-[20px] font-semibold text-txt-primary">Suppliers</h1>
        <p className="text-[13px] text-txt-secondary">
          Seeded supplier records used by the Supplier Profiler (documentation / history score — not an on-site audit).
        </p>
        {loading ? (
          <Card className="!p-4 text-[13px] text-txt-muted">Loading…</Card>
        ) : error ? (
          <Card className="!p-4 text-[13px] text-red-300">{error}</Card>
        ) : rows.length === 0 ? (
          <EmptyState title="No suppliers" description="Run scripts/seed_purelens_demo.py" />
        ) : (
          <div className="grid gap-2">
            {rows.map((s) => (
              <Card key={s.id} className="!p-3 text-[13px]">
                <div className="font-medium text-txt-primary">{s.name}</div>
                <div className="text-txt-secondary text-[12px] mt-1">
                  {s.region} · licence {s.licence_status} · prior violations {s.prior_violations} · docs{' '}
                  {s.doc_completeness}
                </div>
              </Card>
            ))}
          </div>
        )}
      </div>
    </AppLayout>
  )
}
