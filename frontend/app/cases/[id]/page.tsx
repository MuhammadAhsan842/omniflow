'use client'

import React, { useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import { useParams } from 'next/navigation'
import { AppLayout } from '@/components/Layout'
import { Card, Badge, Button } from '@/components/UIComponents'
import { OmniRunResultView } from '@/components/agents/OmniRunResultView'
import { apiClient } from '@/services/apiClient'
import { useNotification } from '@/hooks/useNotification'

type SampleDetail = {
  id: string
  sample_code: string
  region?: string
  gps?: string
  collected_at?: string
  notes?: string
  status?: string
  preliminary_tier?: string
  seed_signals?: string
  demo_key?: string | null
  photo_data_url?: string | null
  inspection_goal?: string
  supplier?: {
    name?: string
    licence_status?: string
    prior_violations?: number
    doc_completeness?: number
  } | null
  complaints?: { summary: string; channel?: string; reported_at?: string }[]
}

function pickDossier(result: unknown): string | undefined {
  if (!result || typeof result !== 'object') return undefined
  const planResults = (result as { plan_results?: Record<string, unknown> }).plan_results
  if (!planResults || typeof planResults !== 'object') return undefined
  for (const res of Object.values(planResults)) {
    if (!res || typeof res !== 'object') continue
    const r = res as { agent?: string; output?: string }
    if (r.agent === 'report' && typeof r.output === 'string' && r.output.trim()) {
      return r.output.slice(0, 4000)
    }
  }
  return undefined
}

export default function CaseDetailPage() {
  const params = useParams()
  const id = String(params?.id || '')
  const { notify } = useNotification()

  const [sample, setSample] = useState<SampleDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [running, setRunning] = useState(false)
  const [resolving, setResolving] = useState(false)
  const [result, setResult] = useState<unknown>(null)
  const [imageDataUrl, setImageDataUrl] = useState<string | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const data = await apiClient.getPurelensSample(id)
      setSample(data as SampleDetail)
      if (data?.photo_data_url) setImageDataUrl(String(data.photo_data_url))
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load case')
      setSample(null)
    } finally {
      setLoading(false)
    }
  }, [id])

  useEffect(() => {
    if (id) void load()
  }, [id, load])

  const onFile = (file: File | null) => {
    if (!file) {
      setImageDataUrl(null)
      return
    }
    if (!file.type.startsWith('image/')) {
      notify('PureLens', 'Please choose an image file', 'error')
      return
    }
    if (file.size > 4_000_000) {
      notify('PureLens', 'Image must be under 4MB', 'error')
      return
    }
    const reader = new FileReader()
    reader.onload = () => {
      setImageDataUrl(typeof reader.result === 'string' ? reader.result : null)
    }
    reader.readAsDataURL(file)
  }

  const runInspection = async () => {
    if (!sample?.inspection_goal) return
    setRunning(true)
    setResult(null)
    try {
      const threadId = `purelens-${sample.id}-${Date.now()}`
      const data = await apiClient.omniflowRun(sample.inspection_goal, threadId, imageDataUrl)
      setResult(data)
      const pending = Boolean((data as { pending_interrupt?: unknown })?.pending_interrupt)
      const tier = String((data as { verdict_tier?: string })?.verdict_tier || sample.preliminary_tier || 'UNKNOWN')
      if (!pending) {
        try {
          await apiClient.savePurelensVerdict(sample.id, {
            tier,
            thread_id: threadId,
            dossier_summary: pickDossier(data),
          })
        } catch {
          /* non-fatal for demo */
        }
      }
      notify(
        'PureLens',
        pending ? 'Paused for human approval (HITL)' : `Inspection completed · tier ${tier}`,
        pending ? 'warning' : 'success',
      )
    } catch (e) {
      const msg =
        e && typeof e === 'object' && 'message' in e
          ? String((e as Error).message)
          : 'Inspection failed'
      notify('PureLens', msg, 'error')
    } finally {
      setRunning(false)
    }
  }

  const resolveInterrupt = async (approved: boolean) => {
    const interruptId =
      result && typeof result === 'object' && result !== null && 'interrupt_id' in result
        ? String((result as { interrupt_id?: unknown }).interrupt_id || '')
        : ''
    if (!interruptId || !sample) {
      notify('PureLens', 'No pending interrupt on this result', 'error')
      return
    }
    setResolving(true)
    try {
      const data = await apiClient.resolveAgentsInterrupt(interruptId, {
        approved,
        note: approved ? 'Inspector approved filing' : 'Inspector rejected filing',
      })
      setResult(data)
      const tier = String(
        (data as { verdict_tier?: string })?.verdict_tier || sample.preliminary_tier || 'CRITICAL',
      )
      try {
        await apiClient.savePurelensVerdict(sample.id, {
          tier,
          thread_id: String((data as { thread_id?: string })?.thread_id || ''),
          interrupt_id: interruptId,
          dossier_summary: pickDossier(data),
        })
      } catch {
        /* non-fatal */
      }
      notify('PureLens', approved ? 'Approved — run resumed' : 'Rejected — run resumed', 'info')
    } catch (e) {
      notify('PureLens', e instanceof Error ? e.message : 'Resolve failed', 'error')
    } finally {
      setResolving(false)
    }
  }

  if (loading) {
    return (
      <AppLayout>
        <div className="p-6 text-[13px] text-txt-muted">Loading case…</div>
      </AppLayout>
    )
  }

  if (error || !sample) {
    return (
      <AppLayout>
        <div className="p-6 space-y-3">
          <p className="text-txt-secondary">{error || 'Case not found.'}</p>
          <Link href="/cases" className="text-brand text-[13px]">← Back to cases</Link>
        </div>
      </AppLayout>
    )
  }

  const pending =
    result && typeof result === 'object' && result !== null
      ? Boolean((result as { pending_interrupt?: unknown }).pending_interrupt)
      : false

  return (
    <AppLayout>
      <div className="space-y-5 p-6 max-w-4xl mx-auto">
        <div>
          <Link href="/cases" className="text-[12px] text-txt-muted hover:text-txt-secondary">← Cases</Link>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <h1 className="text-[20px] font-semibold text-txt-primary font-mono">{sample.sample_code}</h1>
            <Badge variant="amber">{sample.preliminary_tier} preliminary</Badge>
            {sample.demo_key ? <Badge variant="cyan">{sample.demo_key}</Badge> : null}
          </div>
          <p className="text-[13px] text-txt-secondary mt-1">
            {sample.supplier?.name || 'Unknown supplier'} · {sample.region} · {sample.collected_at}
          </p>
        </div>

        <Card className="!p-4 space-y-3">
          <h2 className="text-[13px] font-semibold text-txt-primary">Sample context</h2>
          <dl className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-[12px]">
            <div>
              <span className="text-txt-muted">GPS</span>
              <div className="font-mono text-txt-secondary">{sample.gps || '—'}</div>
            </div>
            <div>
              <span className="text-txt-muted">Seed signals</span>
              <div className="font-mono text-txt-secondary">{sample.seed_signals || '—'}</div>
            </div>
            <div className="sm:col-span-2">
              <span className="text-txt-muted">Field notes</span>
              <p className="text-txt-secondary mt-0.5">{sample.notes}</p>
            </div>
            {sample.supplier ? (
              <div className="sm:col-span-2 text-txt-secondary">
                Supplier: licence {sample.supplier.licence_status}, prior violations{' '}
                {sample.supplier.prior_violations}, doc completeness{' '}
                {sample.supplier.doc_completeness}
              </div>
            ) : null}
          </dl>
          {(sample.complaints || []).length > 0 ? (
            <div>
              <div className="text-[11px] text-txt-muted mb-1">Seeded complaints (rule input)</div>
              <ul className="text-[12px] text-txt-secondary space-y-1">
                {sample.complaints!.map((c, i) => (
                  <li key={i}>• [{c.channel}] {c.summary}</li>
                ))}
              </ul>
            </div>
          ) : null}
        </Card>

        <Card className="!p-4 space-y-3">
          <h2 className="text-[13px] font-semibold text-txt-primary">Run inspection</h2>
          <p className="text-[12px] text-txt-muted">
            Runs Coordinator + specialists (visual / geo / supplier / complaint) → report → verify.
            HIGH/CRITICAL cases include a human gate. Optional photo goes to the Visual Inspector only.
          </p>
          <label className="block text-[12px] text-txt-secondary">
            Sample photo (optional)
            <input
              type="file"
              accept="image/*"
              className="mt-1 block w-full text-[12px] text-txt-muted"
              onChange={(e) => onFile(e.target.files?.[0] ?? null)}
            />
          </label>
          {imageDataUrl ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={imageDataUrl}
              alt="Sample preview"
              className="max-h-40 rounded-md border border-border-subtle object-contain"
            />
          ) : null}
          <div className="flex flex-wrap gap-2">
            <Button variant="primary" disabled={running} onClick={runInspection}>
              {running ? 'Running agents…' : 'Run inspection'}
            </Button>
            {pending ? (
              <>
                <Button variant="secondary" disabled={resolving} onClick={() => resolveInterrupt(true)}>
                  Approve HITL
                </Button>
                <Button variant="secondary" disabled={resolving} onClick={() => resolveInterrupt(false)}>
                  Reject HITL
                </Button>
              </>
            ) : null}
          </div>
        </Card>

        {result ? (
          <Card className="!p-4">
            <h2 className="text-[13px] font-semibold text-txt-primary mb-3">Inspection result</h2>
            {(result as { verdict_tier?: string }).verdict_tier ? (
              <p className="text-[12px] text-txt-secondary mb-3">
                Verdict tier:{' '}
                <span className="font-mono text-txt-primary">
                  {String((result as { verdict_tier?: string }).verdict_tier)}
                </span>
                {' '}(from specialist signal counts; not a lab result)
              </p>
            ) : null}
            <OmniRunResultView result={result} />
          </Card>
        ) : null}
      </div>
    </AppLayout>
  )
}
