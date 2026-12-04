import { useState } from 'react'
import { Link } from 'react-router-dom'
import { encode, useApi } from '../api'
import { useAuth } from '../auth.jsx'
import { ALGO } from '../algorithms.js'
import { Sparkline } from '../components/ChartBlock.jsx'
import { Badge, Change, InfoTip, LiveStamp, num, SectorGrid, signed, Status, StockRow } from '../components/ui.jsx'
import { liveMs } from '../live.js'
import { WeeklyReport } from './Watchlist.jsx'

function crore(n) {
  if (n == null) return '—'
  return `${n >= 0 ? '+' : '−'}₹${new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 }).format(Math.abs(n))} cr`
}

// A titled section separated by space and a hairline, not a floating card
function Section({ title, right, info, children }) {
  return (
    <section className="section">
      <div className="section-head"><h2>{title}{info && <InfoTip text={info} />}</h2>{right}</div>
      {children}
    </section>
  )
}

const FLOW_ABOUT = {
  fii: {
    label: 'FII / FPI net', who: 'Foreign institutional (portfolio) investors: overseas mutual funds, pension funds and hedge funds.',
    why: 'Their flows are large and move quickly. Heavy selling often pulls large-cap stocks and the Nifty down; steady buying lifts them. They react to US interest rates, the dollar and global risk mood.',
  },
  dii: {
    label: 'DII net', who: 'Domestic institutional investors: Indian mutual funds, insurance companies (such as LIC), banks and pension funds.',
    why: 'Monthly SIP money gives them steady cash to invest, so they often buy when foreign investors sell, cushioning the market.',
  },
}

// One tappable flow row that opens a breakdown: buy, sell, net and what it means
function FlowRow({ kind, f }) {
  const [open, setOpen] = useState(false)
  const a = FLOW_ABOUT[kind]
  const total = (f?.buy ?? 0) + (f?.sell ?? 0)
  return (
    <li className="flow">
      <button className="flow-row" onClick={() => setOpen(!open)} aria-expanded={open}>
        <Badge text={a.label} icon="flow" />
        <span className="row-main"><b>{a.label}</b><span className="muted small">{f?.date} · tap for details</span></span>
        <b className={f?.net >= 0 ? 'up' : 'down'}>{crore(f?.net)}</b>
      </button>
      {open && f && (
        <div className="flow-detail">
          <div className="flow-bar" aria-hidden="true">
            <i className="buy" style={{ width: total ? `${(f.buy / total) * 100}%` : '50%' }} />
            <i className="sell" />
          </div>
          <dl className="kv">
            <div><dt>Bought</dt><dd>{crore(f.buy).replace('+', '')}</dd></div>
            <div><dt>Sold</dt><dd>{crore(f.sell).replace('+', '')}</dd></div>
            <div><dt>Net</dt><dd className={f.net >= 0 ? 'up' : 'down'}>{crore(f.net)}</dd></div>
          </dl>
          <p className="small">
            {f.net >= 0 ? 'Net buyers' : 'Net sellers'} on {f.date}: they {f.net >= 0 ? 'bought' : 'sold'} ₹
            {Math.abs(f.net).toLocaleString('en-IN', { maximumFractionDigits: 0 })} crore more than they {f.net >= 0 ? 'sold' : 'bought'}.
          </p>
          <p className="small"><b>Who:</b> {a.who}</p>
          <p className="small"><b>Why it matters:</b> {a.why}</p>
        </div>
      )}
    </li>
  )
}

// Every market index with a live intraday sparkline; tap one for its full chart.
function IndexStrip() {
  const ix = useApi('/api/indices', liveMs(15_000)) // every 15 s while the market is open
  const m = ix.data
  return (
    <Status loading={ix.loading} error={ix.error}>
      {m && (
        <>
          <div className="strip" role="list" aria-label="Market indices">
            {m.indices.map((i) => (
              <Link key={i.key} to={`/index/${i.key}`} className="index-tile" role="listitem">
                <span className="index-name">{i.name}</span>
                <b className="num">{num(i.price)}</b>
                <span className={i.change_pct >= 0 ? 'up small' : 'down small'}>{signed(i.change_pct)}%</span>
                <Sparkline points={i.spark} up={i.change_pct >= 0} />
              </Link>
            ))}
          </div>
          <p className="muted small status-line"><LiveStamp open={m.status.open} /></p>
        </>
      )}
    </Status>
  )
}

// 2 × 2 grid of well-known stocks
function Popular({ t }) {
  return (
    <Section title="Popular stocks">
      <Status loading={t.loading} error={t.error}>
        <div className="tile-grid">
          {t.data?.popular.map((r) => (
            <Link key={r.symbol} to={`/stock/${encode(r.symbol)}`} className="stock-tile">
              <Badge text={r.symbol} />
              <span className="tile-name ellipsis">{r.name?.replace(/\s+(Limited|Ltd\.?)$/i, '') || r.symbol}</span>
              <b className="num">₹{num(r.price)}</b>
              <Change pct={r.change_pct} />
            </Link>
          ))}
        </div>
      </Status>
    </Section>
  )
}

const FILTERS = [['gainers', 'Gainers'], ['losers', 'Losers'], ['volume', 'Volume shockers'], ['movers', 'Biggest moves']]

function TopMovers({ t }) {
  const [tab, setTab] = useState('gainers')
  return (
    <Section title="Top movers today" info={ALGO.movers}>
      <div className="chips" role="tablist" aria-label="Top movers filter">
        {FILTERS.map(([key, label]) => (
          <button key={key} role="tab" className="chip-btn" aria-selected={tab === key} onClick={() => setTab(key)}>{label}</button>
        ))}
      </div>
      <Status loading={t.loading} error={t.error}>
        {t.data && (
          <>
            <ul className="list dense">
              {t.data[tab].map((r) => (
                <StockRow key={r.symbol} symbol={r.symbol} name={tab === 'volume' ? `${r.volume_ratio}× usual volume` : r.name}
                  price={r.price} changePct={r.change_pct} />
              ))}
            </ul>
            {!t.data[tab].length && <p className="muted">No stocks in this list right now.</p>}
            <p className="muted small">Among {t.data.scanned} large NSE stocks.</p>
          </>
        )}
      </Status>
    </Section>
  )
}

export default function Home() {
  const market = useApi('/api/market', 60_000) // refresh every minute
  const trending = useApi('/api/trending', 120_000)
  const { email } = useAuth()
  const watch = useApi(email ? '/api/watchlist' : null, 60_000)
  const m = market.data

  return (
    <>
      <IndexStrip />
      <div className="page-grid">
        <div className="col-main">
          <Popular t={trending} />
          <TopMovers t={trending} />
          <Section title="Sectors today" right={<Link to="/sectors" className="see-all">See all</Link>}>
            <Status loading={market.loading} error={market.error}><SectorGrid sectors={m?.sectors} /></Status>
          </Section>
        </div>

        <div className="col-side">
          {email && <WeeklyReport />}
          <Section title="Your watchlist" right={email && <Link to="/watchlist" className="see-all">See all</Link>}>
            {!email ? (
              <div className="empty">
                <p className="muted">Log in to follow your favourite stocks here.</p>
                <Link className="btn" to="/login">Log in or sign up</Link>
              </div>
            ) : (
              <Status loading={watch.loading} error={watch.error}>
                {watch.data?.length ? (
                  <ul className="list dense">
                    {watch.data.slice(0, 5).map((w) => (
                      <StockRow key={w.exchange + w.symbol} symbol={w.symbol} exchange={w.exchange}
                        name={w.name} price={w.price} changePct={w.change_pct} />
                    ))}
                  </ul>
                ) : <p className="muted">Search for a stock and tap ☆ Watch to add it here.</p>}
              </Status>
            )}
          </Section>

          <Section title="Institutional flows" info={ALGO.flows} right={<span className="muted small">Cash market</span>}>
            <Status loading={market.loading} error={market.error}>
              {m?.fii_dii ? (
                <ul className="list dense">
                  <FlowRow kind="fii" f={m.fii_dii.fii} />
                  <FlowRow kind="dii" f={m.fii_dii.dii} />
                </ul>
              ) : <p className="muted">NSE’s FII/DII data is unavailable right now.</p>}
            </Status>
          </Section>
        </div>
      </div>
    </>
  )
}
