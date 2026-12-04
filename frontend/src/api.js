// Talks to the GrowthLens backend. On a phone, set VITE_API_URL to your computer's or server's address.
import { useCallback, useEffect, useState } from 'react'

export const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export function getToken() {
  try { return localStorage.getItem('gl_token') } catch { return null }
}

export async function api(path, { method = 'GET', body } = {}) {
  const headers = { 'Content-Type': 'application/json' }
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  const res = await fetch(API_URL + path, { method, headers, body: body ? JSON.stringify(body) : undefined })
  const data = await res.json().catch(() => null)
  if (!res.ok) {
    // FastAPI sends errors as {detail: "..."} or a list of validation errors
    const d = data?.detail
    const msg = Array.isArray(d) ? d.map((x) => x.msg).join(', ') : d || `Request failed (${res.status})`
    const err = new Error(msg)
    err.status = res.status
    throw err
  }
  return data
}

// Faster first screen: market data is saved on the device and shown instantly next time, then refreshed.
// Personal data (watchlist, portfolio, alerts...) is never cached, so accounts on a shared device stay separate.
const NO_CACHE = /^\/api\/(watchlist|paper|notifications|alerts|report|auth)/
const MAX_CACHED = 300_000 // characters; very large responses aren't worth the storage

function readCache(path) {
  if (!path || NO_CACHE.test(path)) return null
  try { return JSON.parse(localStorage.getItem('glc:' + path)) } catch { return null }
}
function writeCache(path, data) {
  if (NO_CACHE.test(path)) return
  try {
    const s = JSON.stringify(data)
    if (s.length < MAX_CACHED) localStorage.setItem('glc:' + path, s)
  } catch { /* storage full or blocked: just skip caching */ }
}

// Loads `path` and optionally reloads it every `refreshMs` (used for prices during market hours).
export function useApi(path, refreshMs) {
  const [state, setState] = useState(() => {
    const cached = readCache(path)
    return { data: cached, error: null, loading: !!path && !cached }
  })

  const load = useCallback(async (quiet) => {
    if (!path) return
    if (!quiet) {
      const cached = readCache(path)
      // show the saved copy straight away; the fresh data replaces it when it arrives
      setState((s) => cached ? { data: cached, error: null, loading: false } : { ...s, loading: true, error: null })
      quiet = !!cached
    }
    try {
      const data = await api(path)
      writeCache(path, data)
      setState({ data, error: null, loading: false })
    } catch (error) {
      setState((s) => ({ data: quiet ? s.data : null, error: quiet ? null : error, loading: false }))
    }
  }, [path])

  useEffect(() => {
    load(false)
    if (!refreshMs) return
    const id = setInterval(() => load(true), refreshMs)
    return () => clearInterval(id)
  }, [load, refreshMs])

  return { ...state, reload: () => load(false) }
}

export const encode = (symbol) => encodeURIComponent(symbol)
