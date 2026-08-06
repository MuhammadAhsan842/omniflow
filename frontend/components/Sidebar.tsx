/**
 * Sidebar — grouped navigation with module accents
 */
'use client'

import React, { useEffect, useState } from 'react'
import { useUIStore, useAuthStore } from '@/store'
import { apiClient } from '@/services/apiClient'
import { getApiV1Base } from '@/lib/apiBase'
import { usePathname } from 'next/navigation'
import Link from 'next/link'
import clsx from 'clsx'

type NavItem = {
  id: string
  label: string
  page: string
  icon: React.ReactNode
  badge?: 'live' | 'ai' | 'integrations'
  moduleColor?: string
}

type NavGroup = { label: string | null; items: NavItem[] }

const ICON = {
  dashboard: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="w-[15px] h-[15px]">
      <rect x="3" y="3" width="7" height="7" rx="1.5" />
      <rect x="14" y="3" width="7" height="7" rx="1.5" />
      <rect x="3" y="14" width="7" height="7" rx="1.5" />
      <rect x="14" y="14" width="7" height="7" rx="1.5" />
    </svg>
  ),
  agents: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="w-[15px] h-[15px]">
      <path d="M12 2a3 3 0 0 1 3 3v1h2a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h2V5a3 3 0 0 1 3-3z" />
      <circle cx="9" cy="13" r="1.2" fill="currentColor" />
      <circle cx="15" cy="13" r="1.2" fill="currentColor" />
    </svg>
  ),
  workflows: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="w-[15px] h-[15px]">
      <circle cx="5" cy="12" r="2" />
      <circle cx="19" cy="5" r="2" />
      <circle cx="19" cy="19" r="2" />
      <path d="M7 11.5L17 6.5M7 12.5L17 17.5" />
    </svg>
  ),
  planning: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="w-[15px] h-[15px]">
      <path d="M4 4h16v4H4zM4 10h10v10H4zM16 10h4v4h-4zM16 16h4v4h-4z" />
    </svg>
  ),
  copilot: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="w-[15px] h-[15px]">
      <path d="M12 3a6 6 0 0 0-6 6v4H4v2h16v-2h-2V9a6 6 0 0 0-6-6z" />
      <path d="M9 21h6v-2H9v2z" />
    </svg>
  ),
  users: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="w-[15px] h-[15px]">
      <circle cx="12" cy="8" r="4" />
      <path d="M4 20c0-4 3.6-7 8-7s8 3 8 7" />
    </svg>
  ),
  finance: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="w-[15px] h-[15px]">
      <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2z" />
      <path d="M12 6v2m0 8v2M9.5 9.5l1.5 1 1.5-1 1.5 1 1.5-1M9.5 14.5l1.5-1 1.5 1 1.5-1 1.5 1" />
    </svg>
  ),
  growth: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="w-[15px] h-[15px]">
      <polyline points="22 12 18 12 15 21 9 3 6 12 2 12" />
    </svg>
  ),
  market: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="w-[15px] h-[15px]">
      <path d="M12 20h9" />
      <path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z" />
    </svg>
  ),
  rbac: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="w-[15px] h-[15px]">
      <rect x="3" y="11" width="18" height="11" rx="2" />
      <path d="M7 11V7a5 5 0 0 1 10 0v4" />
    </svg>
  ),
  integrations: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="w-[15px] h-[15px]">
      <path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71" />
      <path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71" />
    </svg>
  ),
  settings: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="w-[15px] h-[15px]">
      <circle cx="12" cy="12" r="3" />
      <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
    </svg>
  ),
  analytics: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="w-[15px] h-[15px]">
      <path d="M3 3v18h18" />
      <rect x="7" y="11" width="3" height="7" rx="1" />
      <rect x="12.5" y="7" width="3" height="11" rx="1" />
      <rect x="18" y="13" width="3" height="5" rx="1" />
    </svg>
  ),
}

const NAV_GROUPS: NavGroup[] = [
  {
    label: null,
    items: [
      { id: 'dashboard', label: 'Dashboard', page: 'dashboard', icon: ICON.dashboard },
      { id: 'agents', label: 'AI Agents', page: 'agents', icon: ICON.agents, badge: 'live' },
      { id: 'workflows', label: 'Workflows', page: 'workflows', icon: ICON.workflows },
      { id: 'planning', label: 'Planning', page: 'planning', icon: ICON.planning },
      { id: 'copilot', label: 'Copilot', page: 'copilot', icon: ICON.copilot, badge: 'ai' },
    ],
  },
  {
    label: 'Modules',
    items: [
      {
        id: 'talentflow',
        label: 'TalentFlow',
        page: 'talentflow',
        icon: ICON.users,
        moduleColor: '#10b981',
      },
      {
        id: 'financeflow',
        label: 'FinanceFlow',
        page: 'financeflow',
        icon: ICON.finance,
        moduleColor: '#f59e0b',
      },
      {
        id: 'growthflow',
        label: 'GrowthFlow',
        page: 'growthflow',
        icon: ICON.growth,
        moduleColor: '#3b82f6',
      },
      {
        id: 'marketflow',
        label: 'MarketFlow',
        page: 'marketflow',
        icon: ICON.market,
        moduleColor: '#a855f7',
      },
      { id: 'analytics', label: 'Analytics', page: 'analytics', icon: ICON.analytics },
    ],
  },
  {
    label: 'Admin',
    items: [
      { id: 'rbac', label: 'Access Control', page: 'rbac', icon: ICON.rbac },
      { id: 'integrations', label: 'Integrations', page: 'integrations', icon: ICON.integrations },
      { id: 'settings', label: 'Settings', page: 'settings', icon: ICON.settings },
    ],
  },
]

export const Sidebar: React.FC = () => {
  const { setCurrentPage } = useUIStore()
  const user = useAuthStore((state) => state.user)
  const pathname = usePathname()
  const [liveBadges, setLiveBadges] = useState<Record<string, string>>({})

  useEffect(() => {
    const apiV1 = getApiV1Base()

    fetch(`${apiV1}/system/status`)
      .then((r) => r.json())
      .then((d) => {
        const s = d.capability_summary || {}
        const n = (Number(s.implemented) || 0) + (Number(s.partial) || 0) + (Number(s.planned) || 0)
        setLiveBadges((b) => ({ ...b, agents_count: String(n) }))
      })
      .catch(() => {})

    apiClient
      .getDashboardKpis()
      .then((k) => {
        if (!k || typeof k !== 'object') return
        const tm = (k as { talent_metrics?: { total_candidates?: number } }).talent_metrics
        setLiveBadges((b) => ({
          ...b,
          workflows: String((k as { active_workflows?: number }).active_workflows ?? 0),
          talentflow: String(tm?.total_candidates ?? 0),
          growthflow: String((k as { ai_tasks_completed?: number }).ai_tasks_completed ?? 0),
        }))
      })
      .catch(() => {})

    Promise.all([
      fetch(`${apiV1}/integrations/health`)
        .then((r) => r.json())
        .catch(() => null),
      fetch(`${apiV1}/integrations/catalog`)
        .then((r) => r.json())
        .catch(() => null),
    ]).then(([healthJson, cat]) => {
      const sum =
        cat && typeof cat === 'object'
          ? (cat as { summary?: { connected?: number; degraded?: number; off?: number; total?: number } }).summary
          : undefined
      if (sum && typeof sum.total === 'number') {
        const off = typeof sum.off === 'number' ? sum.off : 0
        setLiveBadges((b) => ({ ...b, integrations_warning: off === sum.total ? '!' : '' }))
        return
      }
      const crm = Array.isArray(healthJson?.crm_providers) ? healthJson.crm_providers.length : 0
      setLiveBadges((b) => ({ ...b, integrations_warning: crm === 0 ? '!' : '' }))
    })
  }, [])

  const isActive = (page: string) => pathname.includes(`/${page}`) || pathname.endsWith(`/${page}`)

  function badgeText(item: NavItem): string | null {
    if (item.badge === 'live') {
      const n = liveBadges.agents_count
      return n ? `${n} caps` : 'Live'
    }
    if (item.badge === 'ai') return 'AI'
    if (item.badge === 'integrations') return liveBadges.integrations_warning ?? null
    const live = liveBadges[item.id]
    if (live && live !== '0') return live
    return null
  }

  return (
    <aside className="sidebar-of relative z-50 overflow-hidden h-screen shrink-0 flex flex-col">
      <div
        className="pointer-events-none absolute inset-x-0 top-0 h-[160px]"
        style={{
          background:
            'radial-gradient(ellipse 100% 70% at 50% -30%, rgba(99,102,241,0.12) 0%, transparent 65%)',
        }}
      />

      <div className="sidebar-logo-of relative z-[1]">
        <div className="sidebar-logo-icon-of">
          <svg viewBox="0 0 16 16" fill="none" className="w-4 h-4">
            <path
              d="M8 2L13 5V11L8 14L3 11V5L8 2Z"
              stroke="white"
              strokeWidth="1.5"
              strokeLinejoin="round"
            />
            <circle cx="8" cy="8" r="2" fill="white" />
          </svg>
        </div>
        <div className="min-w-0">
          <div className="text-[14px] font-semibold tracking-tight text-txt-primary">OmniFlow</div>
          <div className="text-[10px] text-txt-muted tracking-[0.06em] uppercase mt-0.5">
            Automation platform
          </div>
        </div>
      </div>

      <nav className="flex-1 overflow-y-auto relative z-[1]">
        {NAV_GROUPS.map((group, gi) => (
          <div key={gi}>
            {group.label ? <div className="nav-group-label-of">{group.label}</div> : null}
            <div className="pb-1">
              {group.items.map((item) => {
                const active = isActive(item.page)
                const bt = badgeText(item)
                return (
                  <Link
                    key={item.id}
                    href={`/${item.page}`}
                    onClick={() => setCurrentPage(item.page)}
                    className={clsx('nav-item-of', active && 'active')}
                  >
                    {item.moduleColor ? (
                      <span
                        className="nav-module-dot"
                        style={{ color: item.moduleColor, background: item.moduleColor, boxShadow: `0 0 8px ${item.moduleColor}66` }}
                      />
                    ) : (
                      <span className="text-current opacity-90 shrink-0">{item.icon}</span>
                    )}
                    <span className="truncate">{item.label}</span>
                    {bt ? <span className="nav-badge-of shrink-0">{bt}</span> : null}
                  </Link>
                )
              })}
            </div>
          </div>
        ))}
      </nav>

      <div className="sidebar-footer-of relative z-[1] rounded-[var(--radius-md)] mx-4 px-2 py-2">
        <div className="user-avatar-of">{user?.name?.substring(0, 1).toUpperCase() || 'A'}</div>
        <div className="user-info-of">
          <div className="user-name-of">{user?.name || 'admin'}</div>
          <div className="user-role-of">{user?.role || 'Super Admin'}</div>
        </div>
      </div>
    </aside>
  )
}
