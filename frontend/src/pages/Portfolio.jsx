// Paper (practice) portfolio: virtual ₹1,00,000, real prices, no real money or orders.
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, encode, useApi } from '../api'
import { useAuth } from '../auth.jsx'
import Icon from '../components/icons.jsx'
import { Card, num, rupees, signed, Status } from '../components/ui.jsx'
import { liveMs } from '../live.js'

// Hide/show amounts, remembered on this device
export function usePrivacy() {
  const [hidden, setHidden] = useState(() => { try { return localStorage.getItem('gl_hide') === '1' } catch { return false } })
  function toggle() {
    setHidden(!hidden)
    try { localStorage.setItem('gl_hide', hidden ? '0' : '1') } catch { /* blocked */ }
  }
  return [hidden, toggle]
}

const MASK = '₹ ••••••'

export default function Portfolio() {
  const { email } = useAuth()
  const p = useApi(email ? '/api/paper' : null, liveMs(30_000))
  const [hidden, toggle] = usePrivacy()
  const d = p.data
  const money = (v) => (hidden ? MASK : rupees(v))

  if (!email) {
    return (
      <div className="narrow">
        <h1 className="page-title">Practice portfolio</h1>
        <div className="empty">
          <p>Practise investing with <b>₹1,00,000 of virtual money</b> at real market prices. No real money, no real orders.</p>
          <Link className="btn" to="/login">Log in to start</Link>
        </div>
      </div>
    )
  }

  async function reset() {
    if (!window.confirm('Reset your practice portfolio to ₹1,00,000? All practice trades will be deleted.')) return
    await api('/api/paper/reset', { method: 'POST' })
    p.reload()
  }

  return (
    <div className="narrow">
      <h1 className="page-title">Practice portfolio</h1>
      <p className="muted small">Virtual money at real prices, for learning only. No real orders are placed.</p>
      <Status loading={p.loading} error={p.error}>
        {d && (
          <>
            <section className="summary">
              <div className="summary-top">
                <span className="muted small">Total value</span>
                <button className="icon-btn" onClick={toggle} aria-pressed={hidden} aria-label={hidden ? 'Show amounts' : 'Hide amounts'}>
                  <Icon name={hidden ? 'eyeOff' : 'eye'} />
                </button>
              </div>
              <p className="price num" aria-label={hidden ? 'Amount hidden' : undefined}>{money(d.total)}</p>
              <p className={`num ${d.total_pnl >= 0 ? 'up' : 'down'}`}>
                {hidden ? '•••' : `${signed(d.total_pnl)} (${signed(d.total_pnl_pct)}%)`} <span className="muted">since start</span>
              </p>
              <dl className="kv">
                <div><dt>Cash</dt><dd>{money(d.cash)}</dd></div>
                <div><dt>Invested</dt><dd>{money(d.invested)}</dd></div>
                <div><dt>Current value</dt><dd>{money(d.value)}</dd></div>
              </dl>
            </section>

            <Card title={`Holdings (${d.holdings.length})`}>
              {d.holdings.length ? (
                <ul className="list">
                  {d.holdings.map((h) => (
                    <li key={h.exchange + h.symbol}>
                      <span className="row-main">
                        <Link to={`/stock/${encode(h.symbol)}${h.exchange === 'BSE' ? '?exchange=BSE' : ''}`}><b>{h.symbol}</b></Link>
                        <span className="muted small">{h.qty} shares · avg {hidden ? '•••' : num(h.avg)} · now {num(h.ltp)}</span>
                      </span>
                      <span className="row-end">
                        <b>{money(h.value)}</b>
                        <span className={h.pnl >= 0 ? 'up' : 'down'}>{hidden ? '•••' : `${signed(h.pnl)} (${signed(h.pnl_pct)}%)`}</span>
                      </span>
                    </li>
                  ))}
                </ul>
              ) : <p className="muted">No holdings yet. Open any stock and use <b>Practice trade</b>.</p>}
            </Card>

            {d.trades.length > 0 && (
              <Card title="Recent practice trades">
                <ul className="list">
                  {d.trades.map((t, i) => (
                    <li key={i}>
                      <span className={`pill ${t.side === 'buy' ? 'band-good' : 'band-weak'}`}>{t.side === 'buy' ? 'Bought' : 'Sold'}</span>
                      <span className="row-main"><b>{t.symbol}</b>
                        <span className="muted small">{new Date(t.at).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}</span>
                      </span>
                      <span className="row-end num">{t.qty} × {num(t.price)}</span>
                    </li>
                  ))}
                </ul>
              </Card>
            )}
            <button className="btn outline" onClick={reset}>Reset to ₹1,00,000</button>
          </>
        )}
      </Status>
    </div>
  )
}

// Practice buy/sell panel shown on each stock page
export function PracticeTrade({ symbol, exchange, price }) {
  const { email } = useAuth()
  const [qty, setQty] = useState(1)
  const [msg, setMsg] = useState(null)
  const [busy, setBusy] = useState(false)
  if (!email) return <p className="muted small">Log in to practise buying and selling with virtual money.</p>

  async function trade(side) {
    setBusy(true)
    setMsg(null)
    try {
      const r = await api('/api/paper/trade', { method: 'POST', body: { symbol, exchange, side, qty: Number(qty) } })
      setMsg({ ok: true, text: `Practice ${side === 'buy' ? 'bought' : 'sold'} ${qty} at ${rupees(r.price)}. Virtual cash left: ${rupees(r.cash)}.` })
    } catch (err) {
      setMsg({ ok: false, text: err.message })
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="practice">
      <label className="qty">Quantity
        <input type="number" min="1" max="100000" step="1" value={qty} onChange={(e) => setQty(e.target.value)} />
      </label>
      <p className="muted small">≈ {rupees((Number(qty) || 0) * (price || 0))} of virtual money</p>
      <div className="practice-btns">
        <button className="btn" disabled={busy || !(qty > 0)} onClick={() => trade('buy')}>Practice buy</button>
        <button className="btn outline" disabled={busy || !(qty > 0)} onClick={() => trade('sell')}>Practice sell</button>
      </div>
      {msg && <p className={`small ${msg.ok ? '' : 'error'}`} role="status">{msg.text}</p>}
      <Link to="/portfolio" className="see-all">Open practice portfolio</Link>
    </div>
  )
}
