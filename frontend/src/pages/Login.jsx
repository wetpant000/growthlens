// Sign in three ways: Google (when the server has a Client ID), a one-time email code, or email + password.
import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, useApi } from '../api'
import { useAuth } from '../auth.jsx'
import Icon from '../components/icons.jsx'

function GoogleButton({ clientId, onCredential }) {
  const box = useRef(null)
  useEffect(() => {
    if (!clientId) return
    function render() {
      window.google.accounts.id.initialize({ client_id: clientId, callback: (r) => onCredential(r.credential) })
      window.google.accounts.id.renderButton(box.current, { theme: 'outline', size: 'large', text: 'continue_with', shape: 'rectangular', width: 320 })
    }
    if (window.google?.accounts?.id) { render(); return }
    const s = document.createElement('script') // Google's official sign-in library
    s.src = 'https://accounts.google.com/gsi/client'
    s.async = true
    s.onload = render
    document.head.appendChild(s)
  }, [clientId, onCredential])
  return <div ref={box} className="google-btn" />
}

export default function Login() {
  const [method, setMethod] = useState('code') // 'code' or 'password'
  const [mode, setMode] = useState('login') // password: 'login' or 'signup'
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [code, setCode] = useState('')
  const [codeSent, setCodeSent] = useState(false)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const { enter } = useAuth()
  const navigate = useNavigate()
  const config = useApi('/api/auth/config').data
  const codeOn = config?.email_code !== false // hide "Email me a code" when the server can't send emails

  async function run(fn) {
    setError(null)
    setBusy(true)
    try { await fn() } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  const done = () => navigate('/watchlist')

  const onGoogle = (credential) => run(async () => { await enter('google', { credential }); done() })

  function submitPassword(e) {
    e.preventDefault()
    run(async () => { await enter(mode, { email, password }); done() })
  }
  function sendCode(e) {
    e.preventDefault()
    run(async () => { await api('/api/auth/code/request', { method: 'POST', body: { email } }); setCodeSent(true) })
  }
  function verifyCode(e) {
    e.preventDefault()
    run(async () => { await enter('code/verify', { email, code }); done() })
  }

  return (
    <div className="auth">
      <div className="auth-art" aria-hidden="true"><Icon name="shield" size={44} /></div>
      <h1>Welcome to GrowthLens</h1>
      <p className="muted">Save your watchlist, get alerts and a weekly report card on the stocks you follow.</p>

      {config?.google_client_id && (
        <>
          <GoogleButton clientId={config.google_client_id} onCredential={onGoogle} />
          <p className="or"><span>or</span></p>
        </>
      )}

      {codeOn && <div className="segmented auth-tabs" role="tablist" aria-label="Sign-in method">
        <button role="tab" aria-selected={method === 'code'} onClick={() => { setMethod('code'); setError(null) }}>Email me a code</button>
        <button role="tab" aria-selected={method === 'password'} onClick={() => { setMethod('password'); setError(null) }}>Password</button>
      </div>}

      {method === 'code' && codeOn ? (
        !codeSent ? (
          <form className="form" onSubmit={sendCode}>
            <label>Email<input type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></label>
            {error && <p className="error" role="alert">{error}</p>}
            <button className="btn wide" disabled={busy}>{busy ? 'Sending…' : 'Send login code'}</button>
            <p className="muted small">No password needed. New here? This creates your account.</p>
          </form>
        ) : (
          <form className="form" onSubmit={verifyCode}>
            <p className="small">We sent a 6-digit code to <b>{email}</b>. It expires in 10 minutes.</p>
            {config?.email_code_dev_mode && (
              <p className="small dev-note">Test mode: email sending isn’t set up, so the code is printed in the backend server’s console.</p>
            )}
            <label>Code
              <input inputMode="numeric" autoComplete="one-time-code" pattern="\d{6}" maxLength={6} required
                value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))} />
            </label>
            {error && <p className="error" role="alert">{error}</p>}
            <button className="btn wide" disabled={busy}>{busy ? 'Checking…' : 'Sign in'}</button>
            <button type="button" className="link-btn" onClick={() => { setCodeSent(false); setCode(''); setError(null) }}>
              Use a different email or resend
            </button>
          </form>
        )
      ) : (
        <form className="form" onSubmit={submitPassword}>
          <label>Email<input type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></label>
          <label>Password
            <input type="password" required minLength={8} maxLength={72}
              autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
              value={password} onChange={(e) => setPassword(e.target.value)} />
          </label>
          {mode === 'signup' && <p className="muted small">At least 8 characters.</p>}
          {error && <p className="error" role="alert">{error}</p>}
          <button className="btn wide" disabled={busy}>{busy ? 'Please wait…' : mode === 'login' ? 'Log in' : 'Create account'}</button>
          <button type="button" className="btn outline wide" onClick={() => { setMode(mode === 'login' ? 'signup' : 'login'); setError(null) }}>
            {mode === 'login' ? 'Create an account' : 'I already have an account'}
          </button>
        </form>
      )}
      <p className="muted small trust">Data: NSE, BSE (via Yahoo Finance) and Google News</p>
    </div>
  )
}
