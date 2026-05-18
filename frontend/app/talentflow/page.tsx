'use client'

import React, { useEffect, useMemo, useState } from 'react'
import { AppLayout } from '@/components/Layout'
import { StatCard, Card, Badge, Button, EmptyState } from '@/components/UIComponents'
import { apiClient } from '@/services/apiClient'
import { formatThousands } from '@/lib/format'

type JobRow = {
  id: string
  title?: string
  status?: string
  department?: string
  location?: string
  created_at?: string | null
}

type CandidateRow = {
  id: string
  email?: string
  first_name?: string
  last_name?: string
  status?: string
  job_id?: string
  experience_years?: number
  screening_score?: number | null
  created_at?: string | null
}

function UrgencyBadge({ level }: { level: 'HIGH' | 'MED' | 'LOW' }) {
  const styles = {
    HIGH: { bg: 'var(--accent-red-lt)', color: 'var(--accent-red)', dot: 'var(--accent-red)' },
    MED: { bg: 'var(--accent-amber-lt)', color: 'var(--accent-amber)', dot: 'var(--accent-amber)' },
    LOW: { bg: 'var(--bg-surface-3)', color: 'var(--text-tertiary)', dot: 'var(--text-tertiary)' },
  }[level]
  return (
    <span style={{ background: styles.bg, color: styles.color, padding: '2px 8px', borderRadius: '99px', fontSize: '11px', fontWeight: 500, display: 'inline-flex', alignItems: 'center', gap: '5px', textTransform: 'uppercase', letterSpacing: '0.4px' }}>
      <span style={{ width: '6px', height: '6px', borderRadius: '50%', background: styles.dot, flexShrink: 0 }}/>
      {level}
    </span>
  )
}

function ProfileBadge({ profile }: { profile: string }) {
  return (
    <span style={{ background: 'var(--bg-surface-2)', color: 'var(--text-secondary)', border: '1px solid var(--border-subtle)', padding: '2px 8px', borderRadius: 'var(--radius-sm)', fontSize: '11px', fontWeight: 500 }}>
      {profile}
    </span>
  )
}

export default function TalentFlowPage() {
  const [metrics, setMetrics] = useState<Record<string, number> | null>(null)
  const [candidates, setCandidates] = useState<CandidateRow[]>([])
  const [jobs, setJobs] = useState<JobRow[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let mounted = true
    ;(async () => {
      setLoading(true)
      setError(null)
      try {
        const [dash, candRaw, jobRaw] = await Promise.all([
          apiClient.getDashboardKpis().catch(() => null),
          apiClient.listCandidates(1, 200).catch(() => []),
          apiClient.listJobs(1, 200).catch(() => []),
        ])
        if (!mounted) return
        const tm =
          dash && typeof dash === 'object' && dash !== null && 'talent_metrics' in dash
            ? ((dash as { talent_metrics?: Record<string, number> }).talent_metrics ?? null)
            : null
        setMetrics(tm)
        const c = Array.isArray(candRaw) ? candRaw : []
        const j = Array.isArray(jobRaw) ? jobRaw : []
        setCandidates(c as CandidateRow[])
        setJobs(j as JobRow[])
      } catch (e) {
        if (mounted) setError(e instanceof Error ? e.message : 'Failed to load TalentFlow data')
      } finally {
        if (mounted) setLoading(false)
      }
    })()
    return () => {
      mounted = false
    }
  }, [])

  const jobTitleById = useMemo(() => {
    const m = new Map<string, string>()
    for (const j of jobs) m.set(j.id, j.title || j.id)
    return m
  }, [jobs])

  const openPositions = metrics?.open_jobs ?? 0
  const pipeline = metrics?.total_candidates ?? candidates.length
  const totalJobs = metrics?.total_jobs ?? jobs.length
  const passRate = metrics?.screening_pass_rate
  const passPct = typeof passRate === 'number' ? Math.round(passRate * 1000) / 10 : null

  return (
    <AppLayout>
      <div className="page-header !mb-6">
        <div>
          <h1 className="page-title">TalentFlow</h1>
          <p className="page-subtitle">Hiring pipeline, candidate screening, and AI-assisted staffing recommendations.</p>
        </div>
        <div className="flex gap-2">
          <Button variant="ghost">Export</Button>
          <Button variant="primary">+ New Hire</Button>
        </div>
      </div>

      {error ? (
        <p className="text-[12px] text-red-400 mb-4">{error}</p>
      ) : null}

      <div className="alert-banner mb-5" style={{ background: 'rgba(71,85,105,0.08)', borderColor: 'rgba(71,85,105,0.2)' }}>
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="shrink-0"><path d="M12 22c5.523 0 10-4.477 10-10S17.523 2 12 2 2 6.477 2 12s4.477 10 10 10z"/><path d="M8 12h8M12 8v8"/></svg>
        <div>
          <div className="alert-title" style={{ color: 'var(--text-secondary)' }}>BambooHR not connected</div>
          <div className="alert-sub">Live headcount and capacity data requires BambooHR integration.</div>
        </div>
        <a href="/integrations" className="btn-ghost-sm ml-auto">Configure →</a>
      </div>

      <div className="stats-row grid grid-cols-[repeat(auto-fill,minmax(200px,1fr))] gap-[12px] mb-[20px]">
        <StatCard label="Open positions" value={formatThousands(openPositions)} color="amber" />
        <StatCard label="Total job postings" value={formatThousands(totalJobs)} color="blue" />
        <StatCard label="Candidates" value={formatThousands(pipeline)} color="emerald" />
        <StatCard
          label="Screening pass rate"
          value={passPct != null ? `${passPct}%` : '—'}
          color="violet"
        />
      </div>

      {(() => {
        const topCandidates = candidates
          .filter((c) => typeof c.screening_score === 'number')
          .sort((a, b) => (b.screening_score ?? 0) - (a.screening_score ?? 0))
          .slice(0, 7)
        if (topCandidates.length === 0) return null
        return (
          <Card
            title={
              <>
                AI screening highlights
                <Badge variant="blue" className="ml-2">
                  <svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor" style={{flexShrink:0}}><path d="M12 2L14.5 9.5L22 12L14.5 14.5L12 22L9.5 14.5L2 12L9.5 9.5L12 2Z"/></svg>
                  AI output
                </Badge>
              </>
            }
            headerAction={<span style={{fontSize:'11px',color:'var(--text-tertiary)'}}>Top-scored candidates</span>}
            noPadding
            className="mb-6"
          >
            <table className="data-table w-full">
              <thead>
                <tr>
                  <th>Candidate</th>
                  <th>Match</th>
                  <th>Role</th>
                  <th>Stage</th>
                </tr>
              </thead>
              <tbody>
                {topCandidates.map((c) => {
                  const name = [c.first_name, c.last_name].filter(Boolean).join(' ') || c.email || c.id
                  const score = c.screening_score ?? 0
                  const level: 'HIGH' | 'MED' | 'LOW' = score >= 0.75 ? 'HIGH' : score >= 0.5 ? 'MED' : 'LOW'
                  const roleTitle = c.job_id ? jobTitleById.get(c.job_id) ?? '—' : '—'
                  return (
                    <tr key={c.id}>
                      <td className="font-[600] text-txt-primary">{name}</td>
                      <td><UrgencyBadge level={level} /></td>
                      <td><ProfileBadge profile={roleTitle} /></td>
                      <td className="text-[12px]" style={{color:'var(--text-secondary)'}}>{c.status ?? '—'}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </Card>
        )
      })()}

      <Card title="Open roles" headerAction={
        jobs.length === 0
          ? <span style={{fontSize:'11px',color:'var(--text-tertiary)'}}>0 jobs</span>
          : <Badge variant="amber">{jobs.length} jobs</Badge>
      } noPadding className="mb-4">
        <div className="overflow-x-auto max-h-[200px] overflow-y-auto">
          {jobs.length === 0 ? (
            <div className="flex items-center justify-between px-5 py-3">
              <span style={{fontSize:'12px',color:'var(--text-tertiary)'}}>No open roles</span>
              <button className="btn ghost" style={{fontSize:'12px'}}>+ Post role</button>
            </div>
          ) : (
            <table className="tbl w-full border-collapse">
              <thead className="bg-bg-raised sticky top-0">
                <tr>
                  <th>Title</th>
                  <th>Department</th>
                  <th>Status</th>
                  <th>Location</th>
                </tr>
              </thead>
              <tbody>
                {jobs.map((j) => (
                  <tr key={j.id}>
                    <td className="font-[500]">{j.title || j.id}</td>
                    <td>{j.department ?? '—'}</td>
                    <td>
                      <Badge variant="blue">{j.status ?? '—'}</Badge>
                    </td>
                    <td className="mono text-[11px]">{j.location ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </Card>

      <Card title="Recruitment pipeline" headerAction={<Badge variant="amber">{candidates.length} candidates</Badge>} noPadding>
        <div className="overflow-x-auto max-h-[360px] overflow-y-auto">
          {candidates.length === 0 ? (
            <EmptyState
              title="No candidates in pipeline"
              description="Applicants will appear here as they enter your hiring workflows."
            />
          ) : (
            <table className="tbl w-full border-collapse">
              <thead className="bg-bg-raised sticky top-0">
                <tr>
                  <th>Candidate</th>
                  <th>Role (job)</th>
                  <th>Stage</th>
                  <th>Score</th>
                  <th>Experience</th>
                  <th>Applied</th>
                </tr>
              </thead>
              <tbody>
                {candidates.map((c) => {
                  const name = [c.first_name, c.last_name].filter(Boolean).join(' ') || c.email || c.id
                  return (
                    <tr key={c.id}>
                      <td className="font-[500]">{name}</td>
                      <td>{c.job_id ? jobTitleById.get(c.job_id) ?? c.job_id : '—'}</td>
                      <td>
                        <Badge variant="blue">{c.status ?? '—'}</Badge>
                      </td>
                      <td className="mono">{c.screening_score != null ? `${Math.round(c.screening_score * 100)}%` : '—'}</td>
                      <td className="mono">{c.experience_years ?? '—'}</td>
                      <td className="mono text-[10px]">{c.created_at ? c.created_at.slice(0, 10) : '—'}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          )}
        </div>
      </Card>
    </AppLayout>
  )
}
