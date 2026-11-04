'use client'

import React, { useEffect, useState, useRef } from 'react'
import { useRouter } from 'next/navigation'
import { useAuthStore } from '@/store'
import { apiClient } from '@/services/apiClient'
import { useNotification } from '@/hooks'
import Cookie from 'js-cookie'

const DEMO_EMAIL = 'admin@omniflow.dev'
const DEMO_KEY = 'password123'

function CopyIcon({ size = 12 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
      <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
    </svg>
  )
}

function CheckIcon({ size = 12 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="20 6 9 17 4 12" />
    </svg>
  )
}

function LockIcon({ size = 10 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <rect x="3" y="11" width="18" height="11" rx="2" ry="2" />
      <path d="M7 11V7a5 5 0 0 1 10 0v4" />
    </svg>
  )
}

function Spinner() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" className="login-spinner">
      <circle cx="12" cy="12" r="10" stroke="rgba(255,255,255,0.25)" strokeWidth="3" />
      <path d="M12 2a10 10 0 0 1 10 10" stroke="white" strokeWidth="3" strokeLinecap="round" />
    </svg>
  )
}

export default function LoginPage() {
  const router = useRouter()
  const { setUser, setToken } = useAuthStore()
  const { notify } = useNotification()

  const [email, setEmail] = useState(DEMO_EMAIL)
  const [password, setPassword] = useState(DEMO_KEY)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [mounted, setMounted] = useState(false)
  const [copiedField, setCopiedField] = useState<'email' | 'key' | null>(null)
  const btnRef = useRef<HTMLButtonElement>(null)

  useEffect(() => { setMounted(true) }, [])

  const copyToClipboard = async (value: string, field: 'email' | 'key') => {
    try {
      await navigator.clipboard.writeText(value)
      setCopiedField(field)
      setTimeout(() => setCopiedField(null), 1500)
    } catch { /* clipboard may not be available */ }
  }

  const fillDemo = () => {
    setEmail(DEMO_EMAIL)
    setPassword(DEMO_KEY)
    btnRef.current?.focus()
  }

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    setError(null)

    try {
      const data = await apiClient.login(email, password)

      Cookie.set('access_token', data.access_token, { expires: 7, path: '/' })
      Cookie.set('refresh_token', data.refresh_token, { expires: 7, path: '/' })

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

      setTimeout(() => { router.push('/cases') }, 500)
    } catch (err: any) {
      console.error('Login error:', err)
      const errorMessage = err.response?.data?.detail || err.response?.data?.message || 'Identity verification failed.'
      setError(errorMessage)
      notify('Access Denied', errorMessage, 'error')
      setLoading(false)
    }
  }

  if (!mounted) {
    return (
      <div className="login-page" aria-busy="true" aria-label="Loading sign-in" suppressHydrationWarning>
        <Spinner />
      </div>
    )
  }

  return (
    <div className="login-page">
      <div className="login-glow" />

      <div className="login-container">
        {/* Logo group */}
        <div className="login-logo-group">
          <div className="login-logo-mark">
            <svg viewBox="0 0 16 16" fill="none" width="28" height="28">
              <path d="M8 2L13 5V11L8 14L3 11V5L8 2Z" stroke="white" strokeWidth="1.5" strokeLinejoin="round" />
              <circle cx="8" cy="8" r="2" fill="white" />
            </svg>
          </div>
          <h1 className="login-wordmark">PureLens</h1>
          <p className="login-subtitle">MILK INSPECTION CONSOLE</p>
        </div>

        {/* Form */}
        <form onSubmit={handleLogin} className="login-form">
          <p className="login-welcome">Welcome back</p>

          <div className="login-field-group">
            <label className="login-label" htmlFor="login-email">Email</label>
            <input
              id="login-email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              disabled={loading}
              className="login-input"
              placeholder="name@company.com"
              required
              autoComplete="email"
            />
          </div>

          <div className="login-field-group">
            <label className="login-label" htmlFor="login-key">Access key</label>
            <input
              id="login-key"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              disabled={loading}
              className="login-input"
              placeholder="••••••••"
              required
              autoComplete="current-password"
            />
          </div>

          {error && (
            <div className="login-error">
              <p>{error}</p>
            </div>
          )}

          <button
            ref={btnRef}
            type="submit"
            disabled={loading}
            className="login-submit"
          >
            {loading ? <Spinner /> : 'Sign in'}
          </button>
        </form>

        {/* Demo credentials */}
        <div className="login-demo-section">
          <div className="login-demo-divider">
            <span className="login-demo-label">Demo access</span>
          </div>

          <div className="login-demo-chips">
            <button
              type="button"
              className="login-demo-chip"
              onClick={() => { setEmail(DEMO_EMAIL); copyToClipboard(DEMO_EMAIL, 'email') }}
            >
              <div className="login-demo-chip-left">
                <span className="login-demo-chip-key">Email</span>
                <span className="login-demo-chip-val">{DEMO_EMAIL}</span>
              </div>
              <span className="login-demo-chip-icon">
                {copiedField === 'email' ? <CheckIcon /> : <CopyIcon />}
              </span>
            </button>

            <button
              type="button"
              className="login-demo-chip"
              onClick={() => { setPassword(DEMO_KEY); copyToClipboard(DEMO_KEY, 'key') }}
            >
              <div className="login-demo-chip-left">
                <span className="login-demo-chip-key">Key</span>
                <span className="login-demo-chip-val">{DEMO_KEY}</span>
              </div>
              <span className="login-demo-chip-icon">
                {copiedField === 'key' ? <CheckIcon /> : <CopyIcon />}
              </span>
            </button>
          </div>

          <p className="login-demo-hint">Click to fill &amp; copy</p>

          <button type="button" className="login-demo-fill-btn" onClick={fillDemo}>
            Use demo credentials
          </button>
        </div>

        {/* Footer */}
        <p className="login-footer">
          v1.4.2-stable
          <span className="login-footer-sep">|</span>
          <LockIcon /> Encrypted Connection
          <span className="login-footer-sep">|</span>
          &copy; 2026 PureLens
        </p>
      </div>
    </div>
  )
}
