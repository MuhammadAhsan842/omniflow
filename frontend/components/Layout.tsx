/**
 * Main Layout — waits for auth rehydrate so refresh / deep links keep the session
 */
'use client'

import React, { useEffect, useState } from 'react'
import { usePathname, useRouter } from 'next/navigation'
import Cookie from 'js-cookie'
import { Sidebar } from './Sidebar'
import { Topbar } from './Topbar'
import { ToastContainer } from './Toast'
import { useAuthStore } from '@/store'

interface LayoutProps {
  children: React.ReactNode
}

export const AppLayout: React.FC<LayoutProps> = ({ children }) => {
  const router = useRouter()
  const pathname = usePathname()
  const user = useAuthStore((s) => s.user)
  const token = useAuthStore((s) => s.token)
  const hasHydrated = useAuthStore((s) => s._hasHydrated)
  const setToken = useAuthStore((s) => s.setToken)
  const [ready, setReady] = useState(false)

  useEffect(() => {
    // Zustand persist may finish after first paint
    const unsub = useAuthStore.persist.onFinishHydration(() => {
      useAuthStore.setState({ _hasHydrated: true })
    })
    if (useAuthStore.persist.hasHydrated()) {
      useAuthStore.setState({ _hasHydrated: true })
    }
    return () => {
      unsub()
    }
  }, [])

  useEffect(() => {
    if (!hasHydrated) return
    const cookieTok = Cookie.get('access_token')
    if (!token && cookieTok) {
      setToken(cookieTok)
    }
    const authed = Boolean(user) && Boolean(token || cookieTok)
    if (!authed && pathname !== '/login') {
      router.replace('/login')
      return
    }
    setReady(true)
  }, [hasHydrated, user, token, pathname, router, setToken])

  if (!ready) {
    return (
      <div className="flex h-screen items-center justify-center bg-bg-base text-[13px] text-txt-muted">
        Restoring session…
      </div>
    )
  }

  return (
    <div className="flex h-screen bg-bg-base overflow-hidden">
      <Sidebar />
      <div className="flex-1 flex flex-col overflow-hidden min-w-0">
        <Topbar />
        <main className="flex-1 overflow-y-auto bg-bg-base">
          <div className="page-root">{children}</div>
        </main>
      </div>
      <ToastContainer />
    </div>
  )
}
