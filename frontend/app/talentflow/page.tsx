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
      <div className="mb-[22px] flex items-start justify-between flex-wrap gap-[12px]">
        <div>
          <h2 className="text-[19px] font-[700] text-txt-primary mb-[3px]">TalentFlow</h2>
          <p className="text-[12px] text-txt-secondary">
            HR automation · Live data from `/api/v1/dashboard/kpis` + `/talent/*`
            {loading ? ' · Loading…' : ''}
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="ghost">Export</Button>
          <Button variant="primary">+ New Hire</Button>
        </div>
      </div>

      {error ? (
        <p className="text-[12px] text-red-400 mb-4">{error}</p>
      ) : null}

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

      <Card title="Open roles" headerAction={<Badge variant="amber">{jobs.length} jobs</Badge>} noPadding className="mb-4">
        <div className="overflow-x-auto max-h-[200px] overflow-y-auto">
          {jobs.length === 0 ? (
            <EmptyState title="No job postings yet" description="Create roles in your ATS or via the talent API to populate this table." />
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
