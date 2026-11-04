'use client'

import React, { useEffect, useState } from 'react'
import Link from 'next/link'
import { AppLayout } from '@/components/Layout'
import { Card, Badge, Button, EmptyState } from '@/components/UIComponents'
import { apiClient } from '@/services/apiClient'

type SampleRow = {
  id: string
  sample_code: string
  preliminary_tier?: string
  status?: string
  demo_key?: string | null
  region?: string
}

type AlertRow = {
  id: string
  sample_code: string
  preliminary_tier?: string
}

export default function DashboardPage() {
  const [samples, setSamples] = useState<SampleRow[]>([])
  const [alerts, setAlerts] = useState<AlertRow[]>([])
  const [suppliers, setSuppliers] = useState<number>(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let mounted = true
    ;(async () => {
      setLoading(true)
      try {
        const [s, a, sup] = await Promise.all([
          apiClient.listPurelensSamples().catch(() => []),
          apiClient.listPurelensAlerts().catch(() => []),
          apiClient.listPurelensSuppliers().catch(() => []),
        ])
        if (!mounted) return
        setSamples(Array.isArray(s) ? s : [])
        setAlerts(Array.isArray(a) ? a : [])
        setSuppliers(Array.isArray(sup) ? sup.length : 0)
      } catch (e) {
        if (mounted) setError(e instanceof Error ? e.message : 'Failed to load dashboard')
      } finally {
        if (mounted) setLoading(false)
      }
    })()
    return () => {
      mounted = false
    }
  }, [])

  const clean = samples.find((x) => x.demo_key === 'clean')
  const gate = samples.find((x) => x.demo_key === 'gate')
  const highCrit = samples.filter((x) =>
    ['HIGH', 'CRITICAL'].includes((x.preliminary_tier || '').toUpperCase()),
  ).length

  return (
    <AppLayout>
      <div className="space-y-6 p-6 max-w-5xl mx-auto">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-[11px] uppercase tracking-[0.14em] text-txt-muted mb-1">PureLens</p>
            <h1 className="text-[22px] font-semibold text-txt-primary tracking-tight">Inspection overview</h1>
            <p className="text-[13px] text-txt-secondary mt-1 max-w-xl">
              Milk adulteration screening for regulators. Agents are LLM judgment plus deterministic
              rules — not lab confirmation.
            </p>
          </div>
          <Link href="/cases">
            <Button variant="primary">Open cases</Button>
          </Link>
        </div>

        {loading ? (
          <Card className="!p-5 text-[13px] text-txt-muted">Loading overview…</Card>
        ) : error ? (
          <Card className="!p-5 text-[13px] text-red-300">{error}</Card>
        ) : samples.length === 0 ? (
          <EmptyState
            title="No PureLens cases yet"
            description="Run backend/scripts/seed_purelens_demo.py to load the Mauritius demo set."
          />
        ) : (
          <>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
              <Card className="!p-4">
                <div className="text-[11px] text-txt-muted uppercase tracking-wide">Cases</div>
                <div className="text-[22px] font-semibold text-txt-primary mt-1">{samples.length}</div>
              </Card>
              <Card className="!p-4">
                <div className="text-[11px] text-txt-muted uppercase tracking-wide">Suppliers</div>
                <div className="text-[22px] font-semibold text-txt-primary mt-1">{suppliers}</div>
              </Card>
              <Card className="!p-4">
                <div className="text-[11px] text-txt-muted uppercase tracking-wide">HIGH / CRITICAL</div>
                <div className="text-[22px] font-semibold text-txt-primary mt-1">{highCrit}</div>
              </Card>
              <Card className="!p-4">
                <div className="text-[11px] text-txt-muted uppercase tracking-wide">Alert queue</div>
                <div className="text-[22px] font-semibold text-txt-primary mt-1">{alerts.length}</div>
              </Card>
            </div>

            <Card className="!p-4 space-y-3">
              <h2 className="text-[13px] font-semibold text-txt-primary">Demo path</h2>
              <p className="text-[12px] text-txt-secondary">
                Rehearse these two hard-wired samples. CLEAN should finish without a human gate; GATE
                should pause for Approve / Reject.
              </p>
              <div className="grid gap-2 sm:grid-cols-2">
                {clean ? (
                  <Link href={`/cases/${clean.id}`} className="block">
                    <div className="rounded-lg border border-line px-3 py-3 hover:border-brand/40">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-[13px]">{clean.sample_code}</span>
                        <Badge variant="green">LOW</Badge>
                      </div>
                      <p className="text-[11px] text-txt-muted mt-1">Clean demo · no HITL expected</p>
                    </div>
                  </Link>
                ) : null}
                {gate ? (
                  <Link href={`/cases/${gate.id}`} className="block">
                    <div className="rounded-lg border border-line px-3 py-3 hover:border-brand/40">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-[13px]">{gate.sample_code}</span>
                        <Badge variant="red">CRITICAL</Badge>
                      </div>
                      <p className="text-[11px] text-txt-muted mt-1">Gate demo · HITL required</p>
                    </div>
                  </Link>
                ) : null}
              </div>
            </Card>

            <Card className="!p-4 space-y-2">
              <h2 className="text-[13px] font-semibold text-txt-primary">Inspection pipeline</h2>
              <p className="text-[12px] text-txt-secondary">
                Coordinator → Visual / Geo / Supplier / Complaint (parallel) → Report → Verify →
                human gate when final tier is HIGH or CRITICAL (including photo escalations).
              </p>
              <p className="text-[11px] text-txt-muted">
                Roadmap / Phase 2: RASFF export, adulterant spectral libraries, lab calibration — not
                in this demo.
              </p>
            </Card>
          </>
        )}
      </div>
    </AppLayout>
  )
}
