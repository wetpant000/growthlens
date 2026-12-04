// Small shared pieces used across pages.
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { encode } from '../api'
import Icon from './icons.jsx'
import { timeIST } from '../live.js'

const inr = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2, minimumFractionDigits: 2 })

export function rupees(n) {
  return n == null ? '—' : `₹${inr.format(n)}`
}

export function num(n) {
  return n == null ? '—' : inr.format(n)
}

// Market cap in Indian units: lakh crore / crore
export function bigRupees(n) {
  if (n == null) return '—'
  const crore = n / 1e7
  if (crore >= 1e5) return `₹${(crore / 1e5).toFixed(2)} lakh cr`
  return `₹${new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 }).format(crore)} cr`
}

// A signed figure with a true minus (U+2212), which is as wide as "+" so columns stay aligned
export function signed(n, digits = 2) {
  if (n == null) return '—'
  const s = new Intl.NumberFormat('en-IN', { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(Math.abs(n))
  return `${n >= 0 ? '+' : '−'}${s}`
}

// Up/down shown with an arrow and sign, never colour alone
export function Change({ pct, value, pill }) {
  if (pct == null) return <span className="muted">—</span>
  const up = pct >= 0
  return (
    <span className={`${up ? 'up' : 'down'}${pill ? ' change-pill' : ''}`}>
      {up ? '▲' : '▼'} {value != null && `${signed(value)} `}({signed(pct)}%)
    </span>
  )
}

// ⓘ button that explains how something is calculated: opens on hover (desktop) or tap (phone)
export function InfoTip({ text, label = 'How this is calculated' }) {
  const [open, setOpen] = useState(false)
  return (
    <span className="info" onMouseEnter={() => setOpen(true)} onMouseLeave={() => setOpen(false)}>
      <button type="button" className="info-btn" aria-label={label} aria-expanded={open}
        onClick={() => setOpen((o) => !o)} onBlur={() => setOpen(false)}>i</button>
      {open && <span role="tooltip" className="info-pop">{text}</span>}
    </span>
  )
}

export function Card({ title, children, right, info, className = '' }) {
  return (
    <section className={`card ${className}`}>
      {title && (
        <div className="card-head">
          <h2>{title}{info && <InfoTip text={info} />}</h2>
          {right}
        </div>
      )}
      {children}
    </section>
  )
}

export function Status({ loading, error, children }) {
  if (loading) return <div className="skeleton" aria-label="Loading" />
  if (error) return <p className="error">Couldn’t load this: {error.message}</p>
  return children
}

// Round coloured badge with a stock's initials, like the icons in a transactions list
const TINTS = ['blue', 'yellow', 'green', 'pink', 'violet']
export function Badge({ text, icon }) {
  const tint = TINTS[[...text].reduce((a, c) => a + c.charCodeAt(0), 0) % TINTS.length]
  return <span className={`badge tint-${tint}`}>{icon ? <Icon name={icon} size={18} /> : text.replace(/[^A-Z0-9]/gi, '').slice(0, 2)}</span>
}

// Sector tiles; each opens that sector's page
export function SectorGrid({ sectors }) {
  return (
    <ul className="sector-grid">
      {sectors?.map((s) => (
        <li key={s.key}>
          <Link to={`/sector/${s.key}`} className={s.change_pct >= 0 ? 'sec-up' : 'sec-down'}>
            <span>{s.name}</span>
            <Change pct={s.change_pct} />
          </Link>
        </li>
      ))}
    </ul>
  )
}

// One tappable stock row: optional rank, badge, symbol and name, price, change
export function StockRow({ symbol, exchange = 'NSE', name, price, changePct, extra, rank }) {
  return (
    <li className="stock-row">
      <Link to={`/stock/${encode(symbol)}${exchange === 'BSE' ? '?exchange=BSE' : ''}`}>
        {rank && <span className="rank">{rank}</span>}
        <Badge text={symbol} />
        <span className="row-main">
          <b>{symbol}</b>
          <span className="muted small ellipsis">{name || exchange}</span>
        </span>
        {price !== undefined ? (
          <span className="row-end">
            <b>{num(price)}</b>
            <Change pct={changePct} />
          </span>
        ) : <span className="chev"><Icon name="chevron" size={18} /></span>}
      </Link>
      {extra}
    </li>
  )
}

// "● Live · updated 14:32:05" while the market is open (re-renders each time new data arrives)
export function LiveStamp({ open }) {
  if (!open) return <span>Market closed</span>
  return <span className="live-stamp"><i className="dot live" aria-hidden="true" /> Live · updated {timeIST()}</span>
}
