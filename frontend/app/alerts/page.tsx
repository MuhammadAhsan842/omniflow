'use client'

import React, { useEffect, useState } from 'react'
import Link from 'next/link'
import { AppLayout } from '@/components/Layout'
import { Card, Badge, EmptyState } from '@/components/UIComponents'
import { apiClient } from '@/services/apiClient'

type AlertRow = {
  id: string
  sample_code: string
  preliminary_tier?: string
  status?: string
  region?: string
  demo_key?: string | null
}

export default function AlertsPage() {
  const [rows, setRows] = useState<AlertRow[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let mounted = true
    ;(async () => {
      try {
        const data = await apiClient.listPurelensAlerts()
        if (mounted) setRows(Array.isArray(data) ? data : [])
      } catch (e) {
        if (mounted) setError(e instanceof Error ? e.message : 'Failed to load alerts')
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
        <h1 className="text-[20px] font-semibold text-txt-primary">Alerts</h1>
        <p className="text-[13px] text-txt-secondary">
          Samples with preliminary HIGH / CRITICAL signal levels — likely to require human approval.
        </p>
        {loading ? (
          <Card className="!p-4 text-[13px] text-txt-muted">Loading…</Card>
        ) : error ? (
          <Card className="!p-4 text-[13px] text-red-300">{error}</Card>
        ) : rows.length === 0 ? (
          <EmptyState title="No alerts" description="No HIGH/CRITICAL samples in the current seed set." />
        ) : (
          <div className="grid gap-2">
            {rows.map((c) => (
              <Link key={c.id} href={`/cases/${c.id}`}>
                <Card className="!p-3 flex items-center justify-between gap-3 hover:border-brand/40">
                  <div>
                    <span className="font-mono text-[13px]">{c.sample_code}</span>
                    <div className="text-[11px] text-txt-muted">{c.region}</div>
                  </div>
                  <Badge variant={c.preliminary_tier === 'CRITICAL' ? 'red' : 'amber'}>
                    {c.preliminary_tier}
                  </Badge>
                </Card>
              </Link>
            ))}
          </div>
        )}
      </div>
    </AppLayout>
  )
}
