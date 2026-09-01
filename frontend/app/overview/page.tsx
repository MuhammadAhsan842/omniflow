/**
 * Overview — flagship light-theme dashboard.
 *
 * Comprehensive reference implementation of the friendly SaaS
 * aesthetic: lavender page, white cards, periwinkle brand, mint
 * accents. Wrapped in `.light` so the v1.0 token chain resolves to
 * the tuned light palette (styles/design-tokens.css).
 *
 * Self-contained — no AppLayout/dark chrome. Sections mirror the
 * reference: top nav, KPI row, revenue analytics, priority tasks,
 * AI assistant, manage-projects table.
 */
'use client'

import * as React from 'react'
import {
  ArrowDownRight,
  ArrowUpRight,
  Bell,
  ChevronDown,
  ChevronRight,
  Clock,
  Download,
  FileText,
  Infinity as InfinityIcon,
  MessageSquare,
  MoreVertical,
  Plus,
  Receipt,
  RefreshCw,
  Search,
  Settings,
  Sparkles,
  StickyNote,
  Tag,
  Zap,
} from 'lucide-react'

import { cn } from '@/lib/cn'

/* ------------------------------------------------------------------ */
/* Data                                                                */
/* ------------------------------------------------------------------ */

const NAV_TABS = ['Overview', 'Clients', 'Projects', 'Inbox', 'Analytics'] as const

const KPIS = [
  { label: 'Clients', value: '14', delta: 4, unit: 'count', sub: 'Compare 10 (last month)' },
  { label: 'Revenue', value: '$3,552.00', delta: -8, unit: 'pct', sub: '$3,720.00 (last month)' },
  { label: 'Projects', value: '22', delta: 6, unit: 'count', sub: 'Compare 16 (last month)' },
] as const

const REVENUE_DATA = [
  124, 96, 142, 108, 78, 132, 168, 102, 88, 152, 192, 146, 122, 178, 212, 158,
  138, 188, 148, 172, 222, 196, 162, 208, 242, 218, 182, 252, 232, 268, 286,
]
const REVENUE_X = ['Mar 1', 'Mar 5', 'Mar 10', 'Mar 15', 'Mar 20', 'Mar 25', 'Mar 31']

type Tint = 'violet' | 'blue' | 'amber' | 'green'

const TASKS: {
  icon: React.ComponentType<{ className?: string }>
  tint: Tint
  title: string
  date: string
  progress: string
  desc: string
}[] = [
  {
    icon: RefreshCw,
    tint: 'violet',
    title: 'Follow-ups',
    date: 'Apr 1',
    progress: '3/4 completed',
    desc: 'AI reminders for client follow-ups and check-ins.',
  },
  {
    icon: FileText,
    tint: 'blue',
    title: 'Contract Review',
    date: 'Apr 1',
    progress: '1/2 completed',
    desc: 'AI review and approval of contracts.',
  },
  {
    icon: Receipt,
    tint: 'amber',
    title: 'Invoices',
    date: 'Apr 2',
    progress: '1/5 paid',
    desc: 'Notify customers about payment.',
  },
  {
    icon: Tag,
    tint: 'green',
    title: 'View new offers',
    date: 'Apr 2',
    progress: '3/4 paid',
    desc: 'A quick response to an offer increases trust.',
  },
]

const FILTERS = [
  { label: 'Priority', count: 2 },
  { label: 'Active', count: 4 },
  { label: 'Completed', count: null },
  { label: 'Canceled', count: null },
  { label: 'Recommended', count: 3 },
] as const

type ProjectStatus = 'Draft' | 'In progress' | 'Review' | 'Completed' | 'Canceled'

const PROJECTS: {
  client: string
  task: string
  note: string
  due: string
  price: string
  status: ProjectStatus
}[] = [
  { client: 'Sophie Turner', task: 'Garden Grove Designs', note: 'Logo + brand board', due: 'Apr 2', price: '$25', status: 'Draft' },
  { client: 'Marcus Lee', task: 'Lakeside Branding Kit', note: 'Awaiting assets', due: 'Apr 4', price: '$180', status: 'In progress' },
  { client: 'Ava Chen', task: 'Mobile App Revamp', note: 'Design review', due: 'Apr 6', price: '$420', status: 'Review' },
  { client: 'Diego Santos', task: 'Q3 Marketing Site', note: 'Shipped & invoiced', due: 'Apr 9', price: '$960', status: 'Completed' },
  { client: 'Priya Nair', task: 'Newsletter Templates', note: 'Client paused scope', due: 'Apr 11', price: '$75', status: 'Canceled' },
  { client: 'Liam O’Brien', task: 'Analytics Dashboard', note: 'Sprint 2 of 3', due: 'Apr 14', price: '$1,240', status: 'In progress' },
]

/* ------------------------------------------------------------------ */
/* Shared bits                                                         */
/* ------------------------------------------------------------------ */

const TINT_CLASS: Record<Tint, string> = {
  violet: 'bg-[hsl(250_90%_96%)] text-[hsl(250_72%_62%)]',
  blue: 'bg-[hsl(210_100%_95%)] text-[hsl(210_88%_55%)]',
  amber: 'bg-[hsl(38_100%_92%)] text-[hsl(33_88%_48%)]',
  green: 'bg-[hsl(152_62%_92%)] text-[hsl(152_52%_38%)]',
}

const AVATAR_GRADIENTS = [
  'linear-gradient(135deg, hsl(250 84% 70%), hsl(280 80% 72%))',
  'linear-gradient(135deg, hsl(199 89% 60%), hsl(178 70% 55%))',
  'linear-gradient(135deg, hsl(33 92% 62%), hsl(15 88% 64%))',
  'linear-gradient(135deg, hsl(152 58% 52%), hsl(170 60% 48%))',
  'linear-gradient(135deg, hsl(322 78% 66%), hsl(280 78% 68%))',
  'linear-gradient(135deg, hsl(210 88% 62%), hsl(250 82% 70%))',
]

function initials(name: string) {
  return name
    .split(' ')
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() ?? '')
    .join('')
}

function Avatar({ name, size = 32 }: { name: string; size?: number }) {
  let hash = 0
  for (let i = 0; i < name.length; i++) hash = (hash * 31 + name.charCodeAt(i)) | 0
  const gradient = AVATAR_GRADIENTS[Math.abs(hash) % AVATAR_GRADIENTS.length]
  return (
    <span
      className="inline-flex shrink-0 items-center justify-center rounded-full font-semibold text-white"
      style={{ width: size, height: size, fontSize: size * 0.36, backgroundImage: gradient }}
      aria-hidden
    >
      {initials(name)}
    </span>
  )
}

function SoftIcon({ tint, children }: { tint: Tint; children: React.ReactNode }) {
  return (
    <span
      className={cn(
        'inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl [&_svg]:h-[18px] [&_svg]:w-[18px]',
        TINT_CLASS[tint]
      )}
    >
      {children}
    </span>
  )
}

function Card({ className, children }: { className?: string; children: React.ReactNode }) {
  return (
    <div
      className={cn(
        'rounded-[22px] border border-border-subtle bg-surface-1 shadow-elev-1',
        'transition-shadow duration-ds-base ease-ds-out hover:shadow-elev-2',
        className
      )}
    >
      {children}
    </div>
  )
}

/* ------------------------------------------------------------------ */
/* Top navigation                                                      */
/* ------------------------------------------------------------------ */

function TopNav() {
  const [active, setActive] = React.useState<(typeof NAV_TABS)[number]>('Overview')
  return (
    <header className="flex items-center justify-between gap-4">
      <div className="flex items-center gap-3">
        <div className="flex items-center gap-2">
          <span
            className="inline-flex h-9 w-9 items-center justify-center rounded-xl text-white shadow-elev-1"
            style={{ backgroundImage: 'linear-gradient(135deg, hsl(250 84% 68%), hsl(272 82% 70%))' }}
          >
            <InfinityIcon className="h-[18px] w-[18px]" strokeWidth={2.4} />
          </span>
          <span className="text-[17px] font-semibold tracking-tight text-fg-primary">OmniFlow</span>
        </div>

        <span className="mx-1 h-6 w-px bg-border-default" />

        <div className="flex items-center gap-1.5">
          {[
            { l: 'Ud', g: 'linear-gradient(135deg, hsl(178 64% 46%), hsl(190 70% 50%))' },
            { l: 'Tw', g: 'linear-gradient(135deg, hsl(210 90% 58%), hsl(225 86% 62%))' },
            { l: 'Fi', g: 'linear-gradient(135deg, hsl(152 58% 48%), hsl(168 60% 46%))' },
          ].map((it) => (
            <span
              key={it.l}
              className="inline-flex h-7 w-7 items-center justify-center rounded-full text-[10px] font-bold text-white ring-2 ring-surface-1"
              style={{ backgroundImage: it.g }}
            >
              {it.l}
            </span>
          ))}
          <button
            type="button"
            aria-label="Connect integration"
            className="inline-flex h-7 w-7 items-center justify-center rounded-full border border-dashed border-bd-strong text-fg-tertiary transition-colors hover:border-brand hover:text-brand"
          >
            <Plus className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      <nav className="flex items-center gap-1 rounded-full border border-border-subtle bg-surface-2 p-1">
        {NAV_TABS.map((tab) => (
          <button
            key={tab}
            type="button"
            onClick={() => setActive(tab)}
            className={cn(
              'rounded-full px-4 py-1.5 text-[13px] font-medium transition-colors duration-ds-fast',
              active === tab
                ? 'bg-surface-1 text-fg-primary shadow-elev-1'
                : 'text-fg-secondary hover:text-fg-primary'
            )}
          >
            {tab}
          </button>
        ))}
      </nav>

      <div className="flex items-center gap-2">
        <button
          type="button"
          aria-label="Settings"
          className="inline-flex h-9 w-9 items-center justify-center rounded-full border border-border-subtle bg-surface-1 text-fg-secondary shadow-elev-1 transition-colors hover:text-fg-primary"
        >
          <Settings className="h-[18px] w-[18px]" />
        </button>
        <button
          type="button"
          aria-label="Notifications"
          className="relative inline-flex h-9 w-9 items-center justify-center rounded-full border border-border-subtle bg-surface-1 text-fg-secondary shadow-elev-1 transition-colors hover:text-fg-primary"
        >
          <Bell className="h-[18px] w-[18px]" />
          <span className="absolute right-2 top-2 h-2 w-2 rounded-full bg-[hsl(356_74%_58%)] ring-2 ring-surface-1" />
        </button>
        <Avatar name="Muhammad Ahsan" size={36} />
      </div>
    </header>
  )
}

/* ------------------------------------------------------------------ */
/* KPI cards                                                           */
/* ------------------------------------------------------------------ */

function KpiCard({ label, value, delta, unit, sub }: (typeof KPIS)[number]) {
  const positive = delta >= 0
  return (
    <Card className="p-5">
      <div className="flex items-start justify-between">
        <span className="text-[13px] font-medium text-fg-secondary">{label}</span>
        <span
          className={cn(
            'inline-flex items-center gap-0.5 rounded-full px-2 py-0.5 text-[12px] font-semibold',
            positive
              ? 'bg-status-success-muted text-status-success'
              : 'bg-status-error-muted text-status-error'
          )}
        >
          {positive ? <ArrowUpRight className="h-3 w-3" /> : <ArrowDownRight className="h-3 w-3" />}
          {positive ? '+' : ''}
          {delta}
          {unit === 'pct' ? '%' : ''}
        </span>
      </div>
      <div className="mt-3 text-[30px] font-semibold leading-none tracking-tight text-fg-primary">
        {value}
      </div>
      <div className="mt-2 text-[12px] text-fg-tertiary">{sub}</div>
    </Card>
  )
}

/* ------------------------------------------------------------------ */
/* Revenue analytics + dot chart                                       */
/* ------------------------------------------------------------------ */

function DotChart() {
  const MAX = 300
  const ROWS = 14
  return (
    <div className="flex gap-3">
      <div className="flex h-[200px] flex-col justify-between py-0.5 text-[11px] font-medium text-fg-tertiary">
        <span>$300</span>
        <span>$200</span>
        <span>$100</span>
        <span>0</span>
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex h-[200px] items-end justify-between gap-[3px]">
          {REVENUE_DATA.map((v, i) => {
            const total = Math.max(1, Math.round((v / MAX) * ROWS))
            const projected = Math.min(3, Math.max(1, Math.round(total * 0.18)))
            const actual = Math.max(0, total - projected)
            return (
              <div
                key={i}
                className="flex flex-1 flex-col-reverse items-center gap-[5px] transition-transform duration-ds-fast hover:-translate-y-0.5"
                title={`Mar ${i + 1} · $${v}`}
              >
                {Array.from({ length: actual }).map((_, d) => (
                  <span
                    key={`a${d}`}
                    className="h-[8px] w-[8px] rounded-full"
                    style={{ background: 'hsl(157 64% 50%)' }}
                  />
                ))}
                {Array.from({ length: projected }).map((_, d) => (
                  <span
                    key={`p${d}`}
                    className="h-[8px] w-[8px] rounded-full"
                    style={{ background: 'hsl(157 58% 80%)' }}
                  />
                ))}
              </div>
            )
          })}
        </div>
        <div className="mt-3 flex justify-between text-[11px] font-medium text-fg-tertiary">
          {REVENUE_X.map((l) => (
            <span key={l}>{l}</span>
          ))}
        </div>
      </div>
    </div>
  )
}

function Dropdown({ label }: { label: string }) {
  return (
    <button
      type="button"
      className="inline-flex items-center gap-1.5 rounded-full border border-border-subtle bg-surface-1 px-3 py-1.5 text-[12px] font-medium text-fg-secondary transition-colors hover:text-fg-primary"
    >
      {label}
      <ChevronDown className="h-3.5 w-3.5" />
    </button>
  )
}

function RevenueCard() {
  return (
    <Card className="p-6">
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-[16px] font-semibold tracking-tight text-fg-primary">Revenue Analytics</h2>
        <div className="flex items-center gap-2">
          <Dropdown label="Earnings" />
          <Dropdown label="Last 30 Days" />
          <button
            type="button"
            aria-label="Download report"
            className="inline-flex h-8 w-8 items-center justify-center rounded-full border border-border-subtle bg-surface-1 text-fg-secondary transition-colors hover:text-fg-primary"
          >
            <Download className="h-4 w-4" />
          </button>
        </div>
      </div>

      <div className="mt-6 flex gap-6">
        <div className="flex w-[210px] shrink-0 flex-col gap-4">
          <div className="flex flex-col gap-2">
            <span className="flex items-center gap-2 text-[12px] font-medium text-fg-secondary">
              <span className="h-2.5 w-2.5 rounded-full" style={{ background: 'hsl(157 64% 50%)' }} />
              Actual
            </span>
            <span className="flex items-center gap-2 text-[12px] font-medium text-fg-secondary">
              <span className="h-2.5 w-2.5 rounded-full" style={{ background: 'hsl(157 58% 80%)' }} />
              AI Projected
            </span>
          </div>

          <div className="rounded-2xl bg-brand-muted p-4">
            <p className="text-[12px] leading-relaxed text-fg-secondary">
              Better client communication can boost tips and repeat work. Try faster responses and
              follow-ups!
            </p>
          </div>

          <button
            type="button"
            className="inline-flex items-center justify-center gap-2 rounded-full px-4 py-2.5 text-[13px] font-semibold text-white shadow-elev-2 transition-transform duration-ds-fast hover:-translate-y-0.5"
            style={{ backgroundImage: 'linear-gradient(135deg, hsl(250 84% 68%), hsl(272 82% 70%))' }}
          >
            <Sparkles className="h-4 w-4" />
            Run Analysis
          </button>
        </div>

        <div className="min-w-0 flex-1">
          <DotChart />
        </div>
      </div>
    </Card>
  )
}

/* ------------------------------------------------------------------ */
/* Priority tasks                                                      */
/* ------------------------------------------------------------------ */

function PriorityTasksCard() {
  return (
    <Card className="p-5">
      <div className="flex items-center justify-between">
        <h2 className="text-[16px] font-semibold tracking-tight text-fg-primary">Priority tasks</h2>
        <button type="button" className="text-[12px] font-semibold text-brand transition-colors hover:text-brand-hover">
          See all
        </button>
      </div>

      <ul className="mt-2 flex flex-col">
        {TASKS.map((task, i) => {
          const Icon = task.icon
          return (
            <li key={task.title}>
              <button
                type="button"
                className={cn(
                  'group flex w-full items-center gap-3 py-3 text-left',
                  i !== TASKS.length - 1 && 'border-b border-border-subtle'
                )}
              >
                <SoftIcon tint={task.tint}>
                  <Icon />
                </SoftIcon>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <span className="shrink-0 text-[13px] font-semibold text-fg-primary">
                      {task.title}
                    </span>
                    <span className="flex shrink-0 items-center gap-1 whitespace-nowrap text-[11px] text-fg-tertiary">
                      <Clock className="h-3 w-3" />
                      {task.date}
                    </span>
                    <span className="ml-auto flex shrink-0 items-center gap-1 whitespace-nowrap text-[11px] font-medium text-fg-tertiary">
                      <Sparkles className="h-3 w-3 text-brand" />
                      {task.progress}
                    </span>
                  </div>
                  <p className="mt-0.5 truncate text-[12px] text-fg-secondary">{task.desc}</p>
                </div>
                <ChevronRight className="h-4 w-4 shrink-0 text-fg-tertiary transition-transform group-hover:translate-x-0.5" />
              </button>
            </li>
          )
        })}
      </ul>
    </Card>
  )
}

/* ------------------------------------------------------------------ */
/* AI assistant                                                        */
/* ------------------------------------------------------------------ */

function AssistantCard() {
  const [mode, setMode] = React.useState('OmniFlow')
  const modes = ['OmniFlow', 'GPT Chat', 'Deep Seek']
  const actions = [
    { icon: MessageSquare, label: 'Text Assistance', tint: 'blue' as Tint },
    { icon: Zap, label: 'Process Automation', tint: 'amber' as Tint },
  ]
  return (
    <Card className="overflow-hidden">
      <div
        className="p-6"
        style={{ backgroundImage: 'linear-gradient(160deg, hsl(250 90% 97%), hsl(0 0% 100%))' }}
      >
        <p className="text-[13px] font-medium text-fg-secondary">Hi, Muhammad 👋</p>
        <h2 className="mt-1 text-[22px] font-semibold tracking-tight text-fg-primary">
          How can I help you?
        </h2>

        <div className="mt-4 inline-flex gap-1 rounded-full border border-border-subtle bg-surface-2 p-1">
          {modes.map((m) => (
            <button
              key={m}
              type="button"
              onClick={() => setMode(m)}
              className={cn(
                'rounded-full px-3 py-1.5 text-[12px] font-medium transition-colors duration-ds-fast',
                mode === m ? 'bg-brand text-white shadow-elev-1' : 'text-fg-secondary hover:text-fg-primary'
              )}
            >
              {m}
            </button>
          ))}
        </div>

        <div className="mt-4 grid grid-cols-2 gap-3">
          {actions.map((a) => {
            const Icon = a.icon
            return (
              <button
                key={a.label}
                type="button"
                className="flex flex-col gap-2.5 rounded-2xl border border-border-subtle bg-surface-1 p-4 text-left transition-shadow hover:shadow-elev-2"
              >
                <SoftIcon tint={a.tint}>
                  <Icon />
                </SoftIcon>
                <span className="text-[13px] font-semibold text-fg-primary">{a.label}</span>
              </button>
            )
          })}
        </div>

        <div className="mt-3 flex items-center gap-2 rounded-full border border-border-subtle bg-surface-1 px-4 py-2.5">
          <Search className="h-4 w-4 text-fg-tertiary" />
          <input
            placeholder="Ask OmniFlow anything…"
            className="min-w-0 flex-1 bg-transparent text-[13px] text-fg-primary outline-none placeholder:text-fg-tertiary"
          />
          <button
            type="button"
            aria-label="Send"
            className="inline-flex h-7 w-7 items-center justify-center rounded-full text-white"
            style={{ backgroundImage: 'linear-gradient(135deg, hsl(250 84% 68%), hsl(272 82% 70%))' }}
          >
            <ChevronRight className="h-4 w-4" />
          </button>
        </div>
      </div>
    </Card>
  )
}

/* ------------------------------------------------------------------ */
/* Manage projects table                                               */
/* ------------------------------------------------------------------ */

const STATUS_CLASS: Record<ProjectStatus, string> = {
  Draft: 'bg-status-stub-muted text-status-stub',
  'In progress': 'bg-brand-muted text-brand',
  Review: 'bg-status-needs-review-muted text-status-needs-review',
  Completed: 'bg-status-success-muted text-status-success',
  Canceled: 'bg-status-error-muted text-status-error',
}

function StatusPill({ status }: { status: ProjectStatus }) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-semibold',
        STATUS_CLASS[status]
      )}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current" />
      {status}
    </span>
  )
}

function ProjectsTable() {
  const [active, setActive] = React.useState<string>('Priority')
  return (
    <Card className="p-6">
      <div className="flex items-center justify-between">
        <h2 className="text-[16px] font-semibold tracking-tight text-fg-primary">Manage Projects</h2>
        <button
          type="button"
          aria-label="Search projects"
          className="inline-flex h-8 w-8 items-center justify-center rounded-full border border-border-subtle text-fg-secondary transition-colors hover:text-fg-primary"
        >
          <Search className="h-4 w-4" />
        </button>
      </div>

      <div className="mt-4 flex flex-wrap gap-2">
        {FILTERS.map((f) => (
          <button
            key={f.label}
            type="button"
            onClick={() => setActive(f.label)}
            className={cn(
              'inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-[12px] font-medium transition-colors duration-ds-fast',
              active === f.label
                ? 'bg-brand text-white'
                : 'border border-border-subtle bg-surface-1 text-fg-secondary hover:text-fg-primary'
            )}
          >
            {f.label}
            {f.count != null && (
              <span
                className={cn(
                  'inline-flex h-4 min-w-4 items-center justify-center rounded-full px-1 text-[10px] font-bold',
                  active === f.label ? 'bg-white/25 text-white' : 'bg-surface-2 text-fg-tertiary'
                )}
              >
                {f.count}
              </span>
            )}
          </button>
        ))}
      </div>

      <div className="mt-4 overflow-x-auto">
        <table className="w-full border-collapse">
          <thead>
            <tr className="border-b border-border-subtle text-left">
              {['Client', 'Task', 'Note', 'Due on', 'Price', 'Status', ''].map((h) => (
                <th
                  key={h}
                  className="whitespace-nowrap pb-2.5 pr-4 text-[11px] font-semibold uppercase tracking-wide text-fg-tertiary"
                >
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {PROJECTS.map((p) => (
              <tr
                key={p.task}
                className="border-b border-border-subtle transition-colors last:border-0 hover:bg-surface-2"
              >
                <td className="py-3 pr-4">
                  <div className="flex items-center gap-2.5">
                    <Avatar name={p.client} size={30} />
                    <span className="whitespace-nowrap text-[13px] font-medium text-fg-primary">
                      {p.client}
                    </span>
                  </div>
                </td>
                <td className="whitespace-nowrap py-3 pr-4 text-[13px] text-fg-secondary">{p.task}</td>
                <td className="py-3 pr-4">
                  <span className="flex items-center gap-1.5 text-[12px] text-fg-tertiary">
                    <StickyNote className="h-3.5 w-3.5" />
                    {p.note}
                  </span>
                </td>
                <td className="whitespace-nowrap py-3 pr-4 text-[13px] text-fg-secondary">{p.due}</td>
                <td className="whitespace-nowrap py-3 pr-4 text-[13px] font-semibold text-fg-primary">
                  {p.price}
                </td>
                <td className="py-3 pr-4">
                  <StatusPill status={p.status} />
                </td>
                <td className="py-3">
                  <button
                    type="button"
                    aria-label="Row actions"
                    className="inline-flex h-7 w-7 items-center justify-center rounded-full text-fg-tertiary transition-colors hover:bg-surface-2 hover:text-fg-primary"
                  >
                    <MoreVertical className="h-4 w-4" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  )
}

/* ------------------------------------------------------------------ */
/* Page                                                                */
/* ------------------------------------------------------------------ */

export default function OverviewPage() {
  return (
    <div className="light min-h-screen bg-surface-0 text-fg-primary">
      <div className="mx-auto max-w-[1320px] px-6 py-6 lg:px-10 lg:py-8">
        <TopNav />

        <div className="mt-8 grid grid-cols-1 gap-5 xl:grid-cols-[1fr_380px]">
          {/* left / main column */}
          <div className="flex flex-col gap-5">
            <div className="grid grid-cols-1 gap-5 sm:grid-cols-3">
              {KPIS.map((k) => (
                <KpiCard key={k.label} {...k} />
              ))}
            </div>
            <RevenueCard />
            <ProjectsTable />
          </div>

          {/* right column */}
          <div className="flex flex-col gap-5">
            <PriorityTasksCard />
            <AssistantCard />
          </div>
        </div>
      </div>
    </div>
  )
}
