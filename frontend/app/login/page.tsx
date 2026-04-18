/**
 * Login Page
 */
'use client'

import React, { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { useAuthStore } from '@/store'
import { apiClient } from '@/services/apiClient'
import { useNotification } from '@/hooks'
import Cookie from 'js-cookie'
import clsx from 'clsx'

export default function LoginPage() {
  const router = useRouter()
  const { setUser, setToken } = useAuthStore()
  const { notify } = useNotification()

  const [email, setEmail] = useState('admin@omniflow.dev')
  const [password, setPassword] = useState('password123')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  /** Avoid hydration mismatches when browser extensions inject attributes (e.g. rtrvr-*) into SSR HTML. */
  const [mounted, setMounted] = useState(false)
  useEffect(() => {
    setMounted(true)
  }, [])

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    setError(null)

    try {
      const data = await apiClient.login(email, password)

      // Store tokens in cookies
      Cookie.set('access_token', data.access_token, { expires: 7 })
      Cookie.set('refresh_token', data.refresh_token, { expires: 7 })

      // Update store (API returns `user` next to OAuth-style token fields)
      setUser({
        id: data.user.id,
        email: data.user.email,
        name: data.user.name,
        tenant_id: data.user.tenant_id,
        role: data.user.role,
        permissions: data.user.permissions ?? [],
        created_at: data.user.created_at || new Date().toISOString(),
      })
      setToken(data.access_token)

      notify('Authentication Success', `Access granted. Welcome back, ${data.user.name}!`, 'success', 2000)

      // Redirect to dashboard
      setTimeout(() => {
        router.push('/dashboard')
      }, 500)
    } catch (err: any) {
      console.error('Login error:', err)
      const errorMessage = err.response?.data?.detail || err.response?.data?.message || 'Identity verification failed.'
      setError(errorMessage)
      notify('Access Denied', errorMessage, 'error')
      setLoading(false) // Fix stuck state
    }
  }

  if (!mounted) {
    return (
      <div
        className="min-h-screen bg-bg-void flex items-center justify-center px-4 font-sans"
        aria-busy="true"
        aria-label="Loading sign-in"
        suppressHydrationWarning
      >
        <div className="h-9 w-9 border-2 border-blue/25 border-t-blue rounded-full animate-spin" />
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-bg-void flex items-center justify-center px-4 relative overflow-hidden font-sans">
      {/* Background ambient glow matching the redesign dashboard */}
      <div className="absolute top-0 left-0 right-0 h-[300px] pointer-events-none opacity-50" style={{ background: 'radial-gradient(ellipse 80% 50% at 50% -20%, rgba(59,130,246,0.15) 0%, transparent 80%)' }}></div>
      <div className="absolute bottom-[-100px] right-[-100px] w-[400px] h-[400px] bg-violet-500/5 rounded-full filter blur-[100px] pointer-events-none"></div>

      <div className="relative z-10 w-full max-w-[400px]">
        {/* Brand Header */}
        <div className="text-center mb-[40px] animate-fadeIn">
          <div className="inline-flex items-center justify-center w-[64px] h-[64px] rounded-[18px] mb-[20px] shadow-[0_0_24px_rgba(59,130,246,0.4)]" style={{ background: 'linear-gradient(135deg, #3b82f6 0%, #8b5cf6 100%)' }}>
            <svg viewBox="0 0 16 16" fill="none" className="w-[32px] h-[32px]">
              <path d="M8 2L13 5V11L8 14L3 11V5L8 2Z" stroke="white" strokeWidth="1.5" strokeLinejoin="round"/>
              <circle cx="8" cy="8" r="2" fill="white"/>
            </svg>
          </div>
          <h1 className="text-[32px] font-[800] tracking-[-1px] mb-[4px] bg-clip-text text-transparent" style={{ backgroundImage: 'linear-gradient(135deg, #fff 0%, #93c5fd 100%)' }}>
            OmniFlow
          </h1>
          <p className="text-txt-muted text-[13px] uppercase tracking-[2px] font-[600]">
            Unified Automation Platform
          </p>
        </div>

        {/* Login Card */}
        <div className="bg-bg-surface border border-line rounded-[18px] p-[32px] shadow-[0_24px_64px_rgba(0,0,0,0.6)] backdrop-blur-sm transition-all duration-300 hover:border-line-bright relative">
          {/* Top accent line like in stat cards */}
          <div className="absolute top-0 left-0 right-0 h-[2px] bg-blue rounded-[18px_18px_0_0]"></div>
          
          <h2 className="text-[20px] font-[700] text-txt-primary mb-[28px] tracking-[-0.5px]">Sign In</h2>

          <form onSubmit={handleLogin} className="space-y-[20px]">
            {/* Email */}
            <div>
              <label className="block text-[11px] font-[600] text-txt-muted uppercase tracking-[1px] mb-[8px]">
                Endpoint Email
              </label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                disabled={loading}
                className={clsx(
                  'w-full px-[14px] py-[10px] bg-bg-raised border border-line rounded-[9px]',
                  'text-txt-primary placeholder:text-txt-muted text-[13px]',
                  'outline-none transition-all duration-180 font-sans',
                  'focus:border-blue focus:shadow-[0_0_0_3px_rgba(59,130,246,0.1)]',
                  'disabled:opacity-50 disabled:cursor-not-allowed'
                )}
                placeholder="name@company.com"
                required
              />
            </div>

            {/* Password */}
            <div>
              <label className="block text-[11px] font-[600] text-txt-muted uppercase tracking-[1px] mb-[8px]">
                Access Key
              </label>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                disabled={loading}
                className={clsx(
                  'w-full px-[14px] py-[10px] bg-bg-raised border border-line rounded-[9px]',
                  'text-txt-primary placeholder:text-txt-muted text-[13px]',
                  'outline-none transition-all duration-180 font-sans',
                  'focus:border-blue focus:shadow-[0_0_0_3px_rgba(59,130,246,0.1)]',
                  'disabled:opacity-50 disabled:cursor-not-allowed'
                )}
                placeholder="••••••••"
                required
              />
            </div>

            {/* Error Message */}
            {error && (
              <div className="p-[12px] bg-[rgba(244,63,94,0.12)] border border-[rgba(244,63,94,0.25)] rounded-[9px] animate-fadeIn">
                <p className="text-[12px] text-rose font-[500]">{error}</p>
              </div>
            )}

            {/* Action Buttons */}
            <button
              type="submit"
              disabled={loading}
              className={clsx(
                'w-full h-[44px] flex items-center justify-center gap-[10px]',
                'mt-[12px] rounded-[9px] font-[600] text-[14px] text-white',
                'bg-blue shadow-[0_4px_16px_rgba(59,130,246,0.3)]',
                'hover:bg-[#5b93f7] hover:shadow-[0_0_0_4px_rgba(59,130,246,0.2),0_8px_24px_rgba(59,130,246,0.4)]',
                'hover:-translate-y-[1px] transition-all duration-180 active:translate-y-[1px]',
                'disabled:opacity-50 disabled:cursor-not-allowed'
              )}
            >
              {loading ? (
                <>
                  <div className="w-[16px] h-[16px] border-[2px] border-white/30 border-t-white rounded-full animate-spin" />
                  Authenticating...
                </>
              ) : (
                <>
                  Enter Platform
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                    <line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/>
                  </svg>
                </>
              )}
            </button>
          </form>

          {/* Quick Access Tokens (Demo Info) */}
          <div className="mt-[28px] pt-[20px] border-t border-line">
            <div className="text-[10px] font-[700] text-blue uppercase tracking-[1.5px] mb-[12px]">Demo Credentials</div>
            <div className="space-y-[8px]">
              <div className="flex justify-between items-center text-[11.5px]">
                <span className="text-txt-muted text-[11px]">Email</span>
                <span className="text-txt-secondary font-mono bg-bg-raised px-[6px] py-[2px] rounded border border-line">admin@omniflow.dev</span>
              </div>
              <div className="flex justify-between items-center text-[11.5px]">
                <span className="text-txt-muted text-[11px]">Key</span>
                <span className="text-txt-secondary font-mono bg-bg-raised px-[6px] py-[2px] rounded border border-line">password123</span>
              </div>
            </div>
          </div>
        </div>

        {/* Platform Footer */}
        <p className="text-center text-txt-muted text-[11px] mt-[32px] tracking-[0.5px]">
          v1.4.2-stable · <span className="text-txt-secondary">Encrypted Connection</span> · © 2026 OmniFlow
        </p>
      </div>
    </div>
  )
}
