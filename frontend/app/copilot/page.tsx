'use client'

import React, { useCallback, useRef, useState } from 'react'
import { AppLayout } from '@/components/Layout'
import { Badge, Button } from '@/components/UIComponents'
import { apiClient } from '@/services/apiClient'
import { useNotification } from '@/hooks'
import type { AxiosError } from 'axios'

type TabId = 'draft' | 'summarize' | 'meeting' | 'nl' | 'anomaly'

type ChatMsg = { id: string; role: 'user' | 'assistant'; text: string }

function errDetail(e: unknown): string {
  if (e && typeof e === 'object' && 'response' in e) {
    const ax = e as AxiosError<{ detail?: string | unknown }>
    const d = ax.response?.data?.detail
    if (typeof d === 'string') return d
    if (d != null && typeof d === 'object') return JSON.stringify(d)
  }
  if (e instanceof Error) return e.message
  return 'Request failed'
}

function assistantSummary(tab: TabId, data: unknown): string {
  if (data == null) return 'Done.'
  if (tab === 'summarize') {
    const bullets = (data as { bullets?: string[] }).bullets
    if (Array.isArray(bullets) && bullets.length) {
      return bullets.map((b) => `• ${b}`).join('\n')
    }
  }
  if (tab === 'meeting') {
    const items = (data as { actions?: unknown[] }).actions
    if (Array.isArray(items)) {
      return `Extracted ${items.length} action item(s). See structured output for details.`
    }
  }
  if (tab === 'draft') {
    return 'Workflow DSL generated. Review the structured definition before publishing.'
  }
  if (tab === 'nl') {
    return 'Query finished. Results are in the structured output panel.'
  }
  if (tab === 'anomaly') {
    return 'Anomaly scan complete. Review findings in the panel.'
  }
  return 'Request completed.'
}

const MODES: { id: TabId; label: string; placeholder: string }[] = [
  { id: 'draft', label: 'Draft workflow', placeholder: 'Describe the business process in plain English…' },
  { id: 'summarize', label: 'Summarize', placeholder: 'Paste text to summarize…' },
  { id: 'meeting', label: 'Meeting → actions', placeholder: 'Paste meeting notes or transcript…' },
  { id: 'nl', label: 'NL query', placeholder: 'Ask a question about allowlisted data…' },
  { id: 'anomaly', label: 'Anomaly scan', placeholder: 'Adjust scope below, then send to run scan.' },
]

export default function CopilotPage() {
  const { notify } = useNotification()
  const scrollRef = useRef<HTMLDivElement>(null)
  const [tab, setTab] = useState<TabId>('draft')
  const [busy, setBusy] = useState(false)
  const [messages, setMessages] = useState<ChatMsg[]>([
    {
      id: 'welcome',
      role: 'assistant',
      text: 'Choose a mode, describe what you need, and press send. Structured JSON appears in the right panel for review.',
    },
  ])
  const [panelJson, setPanelJson] = useState<unknown>(null)

  const [draftDesc, setDraftDesc] = useState(
    'When an invoice arrives, validate amount, route to manager if over $5k, else auto-approve.',
  )
  const [sumSubject, setSumSubject] = useState<'workflow_run' | 'audit_trail' | 'record'>('audit_trail')
  const [sumRaw, setSumRaw] = useState('')
  const [meetText, setMeetText] = useState('')
  const [nlQ, setNlQ] = useState('Show recent workflow runs for this tenant')
  const [anomScope, setAnomScope] = useState<'expense' | 'approvals' | 'vendor_payments' | 'all'>('all')
  const [anomDays, setAnomDays] = useState(30)

  const currentInput =
    tab === 'draft'
      ? draftDesc
      : tab === 'summarize'
        ? sumRaw
        : tab === 'meeting'
          ? meetText
          : tab === 'nl'
            ? nlQ
            : `Run ${anomScope} anomaly scan (${anomDays}d)`

  const setCurrentInput = (v: string) => {
    if (tab === 'draft') setDraftDesc(v)
    else if (tab === 'summarize') setSumRaw(v)
    else if (tab === 'meeting') setMeetText(v)
    else if (tab === 'nl') setNlQ(v)
  }

  const pushMsg = useCallback((m: Omit<ChatMsg, 'id'>) => {
    setMessages((prev) => [...prev, { ...m, id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}` }])
    requestAnimationFrame(() => {
      scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' })
    })
  }, [])

  const submit = async () => {
    if (tab === 'anomaly') {
      pushMsg({ role: 'user', text: `Anomaly scan: ${anomScope}, last ${anomDays} days` })
      setBusy(true)
      setPanelJson(null)
      try {
        const r = await apiClient.copilotAnomalyScan(anomScope, anomDays)
        setPanelJson(r)
        pushMsg({ role: 'assistant', text: assistantSummary('anomaly', r) })
        notify('Copilot', 'Anomaly scan complete.', 'info')
      } catch (e) {
        pushMsg({ role: 'assistant', text: errDetail(e) })
        notify('Copilot', errDetail(e), 'error')
      } finally {
        setBusy(false)
      }
      return
    }

    const text = currentInput.trim()
    if (text.length < 2) {
      notify('Copilot', 'Enter a bit more detail before sending.', 'error')
      return
    }

    pushMsg({ role: 'user', text: text.slice(0, 2000) })
    setBusy(true)
    setPanelJson(null)

    try {
      if (tab === 'draft') {
        if (text.length < 3) {
          notify('Copilot', 'Description must be at least 3 characters.', 'error')
          setBusy(false)
          return
        }
        const r = await apiClient.copilotDraftWorkflow(text)
        setPanelJson(r)
        pushMsg({ role: 'assistant', text: assistantSummary('draft', r) })
        notify('Copilot', 'Workflow DSL generated — review before publish.', 'success')
      } else if (tab === 'summarize') {
        const r = await apiClient.copilotSummarize({ subject_type: sumSubject, raw_text: text })
        setPanelJson(r)
        pushMsg({ role: 'assistant', text: assistantSummary('summarize', r) })
        notify('Copilot', 'Summary ready.', 'info')
      } else if (tab === 'meeting') {
        if (text.length < 10) {
          notify('Copilot', 'Meeting notes must be at least 10 characters.', 'error')
          setBusy(false)
          return
        }
        const r = await apiClient.copilotMeetingNotes(text)
        setPanelJson(r)
        pushMsg({ role: 'assistant', text: assistantSummary('meeting', r) })
        notify('Copilot', 'Action items extracted.', 'info')
      } else if (tab === 'nl') {
        const r = await apiClient.copilotNlQuery(text)
        setPanelJson(r)
        pushMsg({ role: 'assistant', text: assistantSummary('nl', r) })
        notify('Copilot', 'Query executed.', 'info')
      }
    } catch (e) {
      pushMsg({ role: 'assistant', text: errDetail(e) })
      notify('Copilot', errDetail(e), 'error')
    } finally {
      setBusy(false)
    }
  }

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      if (!busy) void submit()
    }
  }

  const ph = MODES.find((m) => m.id === tab)?.placeholder ?? ''

  return (
    <AppLayout>
      <div className="page-header !mb-4">
        <div>
          <h1 className="page-title">Omni Copilot</h1>
          <p className="page-subtitle">
            Modes for drafting workflows, summarizing, extracting actions, querying data, and scanning anomalies.
          </p>
        </div>
        <Badge variant="cyan">LLM-assisted</Badge>
      </div>

      <div className="copilot-layout rounded-[var(--radius-lg)] border border-line overflow-hidden bg-bg-surface">
        <div className="copilot-main">
          <div ref={scrollRef} className="copilot-messages">
            {messages.map((m) => (
              <div key={m.id} className={m.role === 'user' ? 'copilot-bubble-user' : 'copilot-bubble-asst'}>
                {m.text.split('\n').map((line, i) => (
                  <React.Fragment key={i}>
                    {i > 0 ? <br /> : null}
                    {line}
                  </React.Fragment>
                ))}
              </div>
            ))}
          </div>

          <div className="copilot-input-area">
            <div className="flex flex-wrap gap-2 mb-3">
              {MODES.map((m) => (
                <button
                  key={m.id}
                  type="button"
                  className={`mode-chip ${tab === m.id ? 'active' : ''}`}
                  onClick={() => setTab(m.id)}
                >
                  {m.label}
                </button>
              ))}
            </div>

            {tab === 'summarize' && (
              <div className="mb-2">
                <label className="text-[11px] text-txt-muted block mb-1">Subject</label>
                <select
                  className="rounded-[var(--radius-md)] border border-line bg-bg-void px-2 py-1.5 text-[12px] text-txt-primary w-full max-w-xs"
                  value={sumSubject}
                  onChange={(e) => setSumSubject(e.target.value as typeof sumSubject)}
                >
                  <option value="workflow_run">Workflow run</option>
                  <option value="audit_trail">Audit trail</option>
                  <option value="record">Record</option>
                </select>
              </div>
            )}

            {tab === 'anomaly' && (
              <div className="flex flex-wrap gap-3 mb-3">
                <div>
                  <label className="text-[11px] text-txt-muted block mb-1">Scope</label>
                  <select
                    className="rounded-[var(--radius-md)] border border-line bg-bg-void px-2 py-1.5 text-[12px] text-txt-primary"
                    value={anomScope}
                    onChange={(e) => setAnomScope(e.target.value as typeof anomScope)}
                  >
                    <option value="all">All</option>
                    <option value="expense">Expense</option>
                    <option value="approvals">Approvals</option>
                    <option value="vendor_payments">Vendor payments</option>
                  </select>
                </div>
                <div>
                  <label className="text-[11px] text-txt-muted block mb-1">Window (days)</label>
                  <input
                    type="number"
                    min={1}
                    max={365}
                    className="w-[100px] rounded-[var(--radius-md)] border border-line bg-bg-void px-2 py-1.5 text-[12px] text-txt-primary"
                    value={anomDays}
                    onChange={(e) => setAnomDays(Number(e.target.value) || 30)}
                  />
                </div>
              </div>
            )}

            <div className="copilot-input-row">
              <textarea
                className="copilot-textarea"
                placeholder={tab === 'anomaly' ? 'Optional note (scan uses scope above)…' : ph}
                value={tab === 'anomaly' ? '' : currentInput}
                onChange={(e) => setCurrentInput(e.target.value)}
                onKeyDown={onKeyDown}
                disabled={tab === 'anomaly'}
                rows={3}
              />
              <button
                type="button"
                className="copilot-send-btn"
                disabled={busy || (tab !== 'anomaly' && !currentInput.trim())}
                onClick={() => void submit()}
                aria-label="Send"
              >
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <line x1="22" y1="2" x2="11" y2="13" />
                  <polygon points="22 2 15 22 11 13 2 9 22 2" />
                </svg>
              </button>
            </div>
            <p className="copilot-hint">Enter to send · Shift+Enter for newline</p>
          </div>
        </div>

        <aside className="copilot-output-panel hidden md:block border-t md:border-t-0 md:border-l border-line">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-txt-muted mb-3">
            Structured output
          </div>
          {panelJson == null ? (
            <p className="text-[13px] text-txt-muted leading-relaxed">
              Results from the last successful run appear here as formatted JSON for review and copy-out.
            </p>
          ) : (
            <pre className="text-[11px] font-mono text-txt-secondary whitespace-pre-wrap break-words leading-relaxed">
              {JSON.stringify(panelJson, null, 2)}
            </pre>
          )}
        </aside>
      </div>
    </AppLayout>
  )
}
