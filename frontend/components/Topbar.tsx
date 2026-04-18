/**
 * Topbar — sticky, search, role, actions
 */
'use client'

import React from 'react'
import { useUIStore, useAuthStore } from '@/store'
import { useRouter } from 'next/navigation'

interface Role {
  id: string
  name: string
  label: string
}

const ROLES: Role[] = [
  { id: 'super_admin', name: 'super_admin', label: 'Super Admin' },
  { id: 'ops_manager', name: 'ops_manager', label: 'Operations Manager' },
  { id: 'hr_director', name: 'hr_director', label: 'HR Director' },
  { id: 'finance_manager', name: 'finance_manager', label: 'Finance Manager' },
  { id: 'sales_lead', name: 'sales_lead', label: 'Sales Lead' },
  { id: 'marketing_head', name: 'marketing_head', label: 'Marketing Head' },
  { id: 'viewer', name: 'viewer', label: 'Viewer (Read-Only)' },
]

export const Topbar: React.FC = () => {
  const { currentRole, setCurrentRole } = useUIStore()
  const { logout } = useAuthStore()
  const router = useRouter()
  const [search, setSearch] = React.useState('')

  React.useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault()
        document.querySelector<HTMLInputElement>('.topbar-search-of')?.focus()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const handleLogout = async () => {
    logout()
    router.push('/login')
  }

  return (
    <header className="topbar-of bg-bg-surface/80">
      <div className="topbar-search-wrap">
        <svg
          className="absolute left-3 top-1/2 -translate-y-1/2 text-txt-muted w-[14px] h-[14px] pointer-events-none"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
        >
          <circle cx="11" cy="11" r="8" />
          <path d="M21 21l-4.35-4.35" />
        </svg>
        <input
          type="search"
          className="topbar-search-of"
          placeholder="Search workflows, agents, modules…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          aria-label="Search"
        />
        <span className="search-hint-of hidden sm:inline">⌘K</span>
      </div>

      <div className="ml-auto flex items-center gap-2 shrink-0">
        <div className="topbar-role-of">
          <svg
            className="w-3.5 h-3.5 text-txt-muted shrink-0"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
          >
            <rect x="3" y="11" width="18" height="11" rx="2" />
            <path d="M7 11V7a5 5 0 0 1 10 0v4" />
          </svg>
          <select
            value={currentRole}
            onChange={(e) => setCurrentRole(e.target.value)}
            aria-label="Role"
          >
            {ROLES.map((role) => (
              <option key={role.id} value={role.id}>
                {role.label}
              </option>
            ))}
          </select>
        </div>

        <button type="button" className="topbar-icon-btn-of" aria-label="Notifications">
          <svg className="w-[15px] h-[15px]" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
            <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9" />
            <path d="M13.73 21a2 2 0 0 1-3.46 0" />
          </svg>
          <span className="notif-dot-of" />
        </button>

        <button type="button" className="topbar-icon-btn-of" aria-label="Help">
          <svg className="w-[15px] h-[15px]" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
            <circle cx="12" cy="12" r="10" />
            <path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3" />
            <line x1="12" y1="17" x2="12.01" y2="17" strokeWidth="2.5" />
          </svg>
        </button>

        <button type="button" className="topbar-icon-btn-of" aria-label="Sign out" onClick={() => void handleLogout()}>
          <svg className="w-[15px] h-[15px]" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
            <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
            <polyline points="16 17 21 12 16 7" />
            <line x1="21" y1="12" x2="9" y2="12" />
          </svg>
        </button>
      </div>
    </header>
  )
}
