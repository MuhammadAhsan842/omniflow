/**
 * Topbar — PureLens demo chrome (no dead controls)
 */
'use client'

import React from 'react'
import { useAuthStore } from '@/store'
import { useRouter } from 'next/navigation'
import Cookie from 'js-cookie'

export const Topbar: React.FC = () => {
  const { logout, user } = useAuthStore()
  const router = useRouter()

  const handleLogout = async () => {
    logout()
    Cookie.remove('access_token', { path: '/' })
    Cookie.remove('refresh_token', { path: '/' })
    router.push('/login')
  }

  return (
    <header className="topbar-of bg-bg-surface/80">
      <div className="min-w-0 px-1">
        <div className="text-[13px] font-medium text-txt-primary truncate">
          PureLens inspection console
        </div>
        <div className="text-[11px] text-txt-muted truncate">
          Milk adulteration screening · Mauritius regulator demo
        </div>
      </div>

      <div className="ml-auto flex items-center gap-3 shrink-0">
        <div className="hidden sm:flex flex-col items-end text-right">
          <span className="text-[12px] text-txt-primary">{user?.name || user?.email || 'Inspector'}</span>
          <span className="text-[10px] text-txt-muted uppercase tracking-wide">Regulator · Inspector</span>
        </div>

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
