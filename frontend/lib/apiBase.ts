/**
 * Resolve API base for `/api/v1` routes.
 * In the browser, default to same-origin `/api/v1` (Next.js rewrites → backend) to avoid CORS
 * and avoid `localhost` vs `127.0.0.1` mismatches with uvicorn.
 * On the server, use API_INTERNAL_URL (or 127.0.0.1:8000) for direct calls.
 */

/** Map `http(s)://localhost` → `http(s)://127.0.0.1` so Node SSR matches a typical uvicorn bind. */
export function normalizeLoopbackInUrl(url: string): string {
  const u = url.trim()
  if (!u || u.startsWith('/')) return u
  return u.replace(/^(https?:\/\/)localhost(?=[:/]|$)/i, (_m, proto: string) => `${proto}127.0.0.1`)
}

export function getApiV1Base(): string {
  const raw = (process.env.NEXT_PUBLIC_API_URL || '').trim()
  const env = raw ? normalizeLoopbackInUrl(raw) : ''
  if (env) return env.replace(/\/$/, '')
  if (typeof window !== 'undefined') return '/api/v1'
  const internal = normalizeLoopbackInUrl(
    process.env.API_INTERNAL_URL || 'http://127.0.0.1:8000',
  ).replace(/\/$/, '')
  return `${internal}/api/v1`
}

/** Backend origin for /docs and absolute fetches when the public base is relative. */
export function getBackendOrigin(): string {
  const raw = (process.env.NEXT_PUBLIC_API_URL || '').trim()
  if (raw) {
    const n = normalizeLoopbackInUrl(raw)
    if (n.startsWith('/')) {
      return normalizeLoopbackInUrl(
        process.env.API_INTERNAL_URL || 'http://127.0.0.1:8000',
      ).replace(/\/$/, '')
    }
    const stripped = n.replace(/\/api\/v1\/?$/, '').replace(/\/$/, '')
    if (stripped) return stripped
  }
  return normalizeLoopbackInUrl(process.env.API_INTERNAL_URL || 'http://127.0.0.1:8000').replace(
    /\/$/,
    '',
  )
}
