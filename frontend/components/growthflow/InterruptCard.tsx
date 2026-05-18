'use client'

import React from 'react'
import dayjs from 'dayjs'
import relativeTime from 'dayjs/plugin/relativeTime'

dayjs.extend(relativeTime)

export function parseInboxRow(row: unknown): {
  id: string
  goal: string
  createdAt: string | null
  raw: unknown
} {
  if (row && typeof row === 'object') {
    const o = row as Record<string, unknown>
    const id = String(o.id ?? o.thread_id ?? o.interrupt_id ?? `row-${Math.random().toString(36).slice(2, 9)}`)
    const goal = String(o.goal ?? o.summary ?? o.title ?? o.message ?? o.prompt ?? 'Approval requested')
    const createdAt =
      (typeof o.created_at === 'string' && o.created_at) ||
      (typeof o.ts === 'string' && o.ts) ||
      (typeof o.updated_at === 'string' && o.updated_at) ||
      null
    return { id, goal, createdAt, raw: row }
  }
  return { id: 'unknown', goal: String(row), createdAt: null, raw: row }
}

export function InterruptCard({
  interrupt,
}: {
  interrupt: ReturnType<typeof parseInboxRow>
}) {
  const t = interrupt.createdAt ? dayjs(interrupt.createdAt).fromNow() : 'Recently'
  const shortId = interrupt.id.length > 12 ? interrupt.id.slice(0, 8) : interrupt.id
  const goalPreview =
    interrupt.goal.length > 140 ? `${interrupt.goal.slice(0, 140)}…` : interrupt.goal

  return (
    <div className="interrupt-card">
      <div className="interrupt-header">
        <div className="interrupt-icon" aria-hidden>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" />
            <line x1="12" y1="9" x2="12" y2="13" />
            <line x1="12" y1="17" x2="12.01" y2="17" />
          </svg>
        </div>
        <div className="interrupt-meta">
          <span className="interrupt-title">Human approval required</span>
          <span className="interrupt-time">{t}</span>
        </div>
        <span className="interrupt-id shrink-0">#{shortId}</span>
      </div>
      <p className="interrupt-goal">{goalPreview}</p>
      <div className="approval-chain" aria-label="Approval chain">
        <div className="approval-step done">
          <svg className="approval-dot" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3"><polyline points="20 6 9 17 4 12"/></svg>
          <span>
            <strong>Submitter</strong>
            <small>Workflow owner</small>
          </span>
        </div>
        <span className="approval-connector" />
        <div className="approval-step active">
          <span className="approval-dot">2</span>
          <span>
            <strong>Manager</strong>
            <small>Reviewing now</small>
          </span>
        </div>
        <span className="approval-connector" />
        <div className="approval-step">
          <span className="approval-dot">3</span>
          <span>
            <strong>CFO</strong>
            <small>Final gate</small>
          </span>
        </div>
      </div>
      <div className="interrupt-actions">
        <button type="button" className="btn-approve">
          Approve
        </button>
        <button type="button" className="btn-reject">
          Reject
        </button>
        <button type="button" className="btn-ghost-sm">
          View details
        </button>
      </div>
    </div>
  )
}
