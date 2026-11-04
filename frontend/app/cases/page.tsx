'use client'

import React, { useEffect, useState } from 'react'
import Link from 'next/link'
import { AppLayout } from '@/components/Layout'
import { Card, Badge, Button, EmptyState } from '@/components/UIComponents'
import { apiClient } from '@/services/apiClient'

type SampleRow = {
  id: string
  sample_code: string
  region?: string
  collected_at?: string
  notes?: string
  status?: string
  preliminary_tier?: string
  demo_key?: string | null
}

const tierVariant: Record<string, 'green' | 'blue' | 'amber' | 'red'> = {
  LOW: 'green',
  MEDIUM: 'blue',
  HIGH: 'amber',
  CRITICAL: 'red',
}

export default function CasesPage() {
  const [rows, setRows] = useState<SampleRow[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let mounted = true
    ;(async () => {
      setLoading(true)
      setError(null)
      try {
        const data = await apiClient.listPurelensSamples()
        if (!mounted) return
        setRows(Array.isArray(data) ? data : [])
      } catch (e) {
        if (mounted) setError(e instanceof Error ? e.message : 'Failed to load cases')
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
      <div className="space-y-6 p-6 max-w-6xl mx-auto">
        <div>
          <p className="text-[11px] uppercase tracking-[0.14em] text-txt-muted mb-1">PureLens</p>
          <h1 className="text-[22px] font-semibold text-txt-primary tracking-tight">Inspection cases</h1>
          <p className="text-[13px] text-txt-secondary mt-1 max-w-2xl">
            Open a milk sample and run the inspection pipeline. Agents are LLM judgment plus deterministic
            rules — not lab confirmation. Demo cases: MU-MLK-CLEAN (LOW) and MU-MLK-GATE (CRITICAL + HITL).
          </p>
        </div>

        {loading ? (
          <Card className="!p-6 text-[13px] text-txt-muted">Loading cases…</Card>
        ) : error ? (
          <Card className="!p-6 text-[13px] text-red-300">{error}</Card>
        ) : rows.length === 0 ? (
          <EmptyState title="No cases yet" description="Run the PureLens seed script to load demo samples." />
        ) : (
          <div className="grid gap-3">
            {rows.map((c) => (
              <Card key={c.id} className="!p-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="min-w-0 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-[13px] text-txt-primary">{c.sample_code}</span>
                      <Badge variant={tierVariant[(c.preliminary_tier || '').toUpperCase()] || 'blue'}>
                        {c.preliminary_tier || '—'}
                      </Badge>
                      {c.demo_key ? (
                        <Badge variant="cyan">{c.demo_key}</Badge>
                      ) : null}
                      <span className="text-[11px] text-txt-muted uppercase tracking-wide">{c.status}</span>
                    </div>
                    <div className="text-[13px] text-txt-secondary">
                      {c.region || '—'} · {c.collected_at || '—'}
                    </div>
                    <p className="text-[12px] text-txt-muted line-clamp-2">{c.notes}</p>
                  </div>
                  <Link href={`/cases/${c.id}`}>
                    <Button variant="primary">Open case</Button>
                  </Link>
                </div>
              </Card>
            ))}
          </div>
        )}
      </div>
    </AppLayout>
  )
}
