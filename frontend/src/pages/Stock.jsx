import { useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api, encode, useApi } from '../api'
import { useAuth } from '../auth.jsx'
import Icon from '../components/icons.jsx'
import ChartBlock, { RangeBar } from '../components/ChartBlock.jsx'
import { ALGO, CHECKS } from '../algorithms.js'
import { liveMs } from '../live.js'
import { bigRupees, Card, InfoTip, LiveStamp, rupees, signed, Status } from '../components/ui.jsx'

export default function Stock() {
  const { symbol } = useParams()
  const [params, setParams] = useSearchParams()
  const navigate = useNavigate()
  const exchange = params.get('exchange') === 'BSE' ? 'BSE' : 'NSE'
  const base = `/api/stocks/${encode(symbol)}`
  const q = `?exchange=${exchange}`

  const overview = useApi(base + q, liveMs(15_000)) // price every 15 s while the market is open
  const technicals = useApi(`${base}/technicals${q}`)
  const health = useApi(`${base}/health${q}`)
  const prediction = useApi(`${base}/prediction${q}`)
  const news = useApi(`${base}/news${q}`)
  const why = useApi(`${base}/why${q}`, liveMs(60_000, 0))
  const risk = useApi(`${base}/risk${q}`)
  const o = overview.data

  return (
    <div className="page-grid">
      <div className="col-main">
        {/* Plain header: name, big price, change. No card. */}
        <section className="stock-header">
          <div className="stock-top">
            <button className="icon-plain" onClick={() => navigate(-1)} aria-label="Back"><Icon name="back" /></button>
            {o && <div className="top-actions"><AlertButton symbol={o.symbol} exchange={exchange} price={o.quote.price} /><WatchButton symbol={o.symbol} exchange={exchange} /></div>}
          </div>
          <Status loading={overview.loading} error={overview.error}>
            {o && (
              <>
                <div className="name-row">
                  <h1 className="stock-name">{o.name}</h1>
                  <div className="segmented xs" role="tablist" aria-label="Exchange">
                    {['NSE', 'BSE'].map((ex) => (
                      <button key={ex} role="tab" aria-selected={ex === exchange}
                        onClick={() => setParams(ex === 'NSE' ? {} : { exchange: ex })}>{ex}</button>
                    ))}
                  </div>
                </div>
                <p className="price num">{rupees(o.quote.price)}</p>
                <p className={`price-change num ${o.quote.change_pct >= 0 ? 'up' : 'down'}`}>
                  {signed(o.quote.change)} ({signed(o.quote.change_pct)}%) <span className="muted">1D</span>
                </p>
                <p className="muted small stock-meta">
                  {o.symbol} · {o.fundamentals.sector || 'Sector unknown'} · <LiveStamp open={o.status.open} />
                </p>
              </>
            )}
          </Status>
        </section>

        <ChartBlock basePath={base} query={q} />

        <Card title="Why did it move today?" info={ALGO.why}>
          <Status loading={why.loading} error={why.error}><WhyMoved w={why.data} /></Status>
        </Card>

        {o && (
          <Card title="Performance" info={ALGO.performance}>
            <RangeBar low={o.quote.day_low} high={o.quote.day_high} value={o.quote.price} lowLabel="Today’s low" highLabel="Today’s high" fmt={rupees} />
            <RangeBar low={o.quote.year_low} high={o.quote.year_high} value={o.quote.price} lowLabel="52W low" highLabel="52W high" fmt={rupees} />
            <dl className="kv">
              <div><dt>Open</dt><dd>{rupees(o.quote.open)}</dd></div>
              <div><dt>Prev. close</dt><dd>{rupees(o.quote.previous_close)}</dd></div>
              <div><dt>Volume</dt><dd>{o.quote.volume != null ? o.quote.volume.toLocaleString('en-IN') : '—'}</dd></div>
            </dl>
          </Card>
        )}

        {o && (
          <Card title="Fundamentals">
            <dl className="kv two">
              <div><dt>Market cap</dt><dd>{bigRupees(o.quote.market_cap)}</dd></div>
              <div><dt>ROE</dt><dd>{o.fundamentals.roe != null ? `${(o.fundamentals.roe * 100).toFixed(2)}%` : '—'}</dd></div>
              <div><dt>P/E ratio (TTM)</dt><dd>{o.fundamentals.pe ?? '—'}</dd></div>
              <div><dt>P/B ratio</dt><dd>{o.fundamentals.pb ?? '—'}</dd></div>
              <div><dt>Debt to equity</dt><dd>{o.fundamentals.debt_to_equity ?? '—'}</dd></div>
              <div><dt>Dividend yield</dt><dd>{o.fundamentals.dividend_yield != null ? `${o.fundamentals.dividend_yield}%` : '—'}</dd></div>
              <div><dt>Profit margin</dt><dd>{o.fundamentals.profit_margin != null ? `${(o.fundamentals.profit_margin * 100).toFixed(2)}%` : '—'}</dd></div>
              <div><dt>Industry</dt><dd>{o.fundamentals.industry || '—'}</dd></div>
            </dl>
          </Card>
        )}

        <Card title="Latest news" info={ALGO.news}>
          <Status loading={news.loading} error={news.error}><News n={news.data} /></Status>
        </Card>

        {o && <About f={o.fundamentals} name={o.name} />}

        <Card title="Technical insights" info={ALGO.technicals}>
          <Status loading={technicals.loading} error={technicals.error}>
            <ul className="list">
              {technicals.data?.items.map((t) => (
                <li key={t.name} className="tech">
                  <span className="row-main"><b>{t.name}</b><span className="muted small">{t.meaning}</span></span>
                  <b>{t.value}</b>
                </li>
              ))}
            </ul>
          </Status>
        </Card>
      </div>

      <div className="col-side">
        <Card title="Stock Health Score" info={ALGO.health} right={<Link to="/how-we-test" className="see-all">How we test</Link>}>
          <Status loading={health.loading} error={health.error}><Health h={health.data} /></Status>
        </Card>

        <Card title="5-day outlook" info={ALGO.prediction} right={<Link to="/predictions" className="see-all">Track record</Link>}>
          <Status loading={prediction.loading} error={prediction.error}><Prediction p={prediction.data} /></Status>
        </Card>

        <Card title="Unusual activity check" info={ALGO.risk}>
          <Status loading={risk.loading} error={risk.error}><Risk r={risk.data} /></Status>
        </Card>
      </div>
    </div>
  )
}

// "Alert" button that opens a small form: price above/below, volume spike, Health Score change
function AlertButton({ symbol, exchange, price }) {
  const { email } = useAuth()
  const [open, setOpen] = useState(false)
  const [kind, setKind] = useState('price_above')
  const [value, setValue] = useState('')
  const [msg, setMsg] = useState(null)
  if (!email) return <Link className="btn light" to="/login"><Icon name="bell" size={16} /> Alert</Link>
  const needsPrice = kind === 'price_above' || kind === 'price_below'

  async function save(e) {
    e.preventDefault()
    setMsg(null)
    try {
      const threshold = kind === 'health_change' ? undefined : Number(value || (kind === 'volume_spike' ? 2 : 0))
      await api('/api/alerts', { method: 'POST', body: { symbol, exchange, kind, threshold } })
      setMsg({ ok: true, text: 'Alert set. You’ll find it under Notifications.' })
      setValue('')
    } catch (err) {
      setMsg({ ok: false, text: err.message })
    }
  }

  return (
    <span className="alert-wrap">
      <button className="btn light" onClick={() => { setOpen(!open); setMsg(null) }} aria-expanded={open}><Icon name="bell" size={16} /> Alert</button>
      {open && (
        <form className="alert-pop" onSubmit={save}>
          <b>Alert me when {symbol}…</b>
          <select value={kind} onChange={(e) => setKind(e.target.value)} aria-label="Alert type">
            <option value="price_above">price rises above</option>
            <option value="price_below">price falls below</option>
            <option value="volume_spike">volume is unusually high</option>
            <option value="health_change">Health Score band changes</option>
          </select>
          {needsPrice && (
            <input type="number" step="0.05" min="0.05" required inputMode="decimal" value={value}
              placeholder={`e.g. ${Math.round((price || 0) * (kind === 'price_above' ? 1.05 : 0.95))}`}
              onChange={(e) => setValue(e.target.value)} aria-label="Price in rupees" />
          )}
          {kind === 'volume_spike' && (
            <input type="number" step="0.5" min="1.5" value={value} placeholder="2 (× usual volume)"
              onChange={(e) => setValue(e.target.value)} aria-label="Volume multiple" />
          )}
          <button className="btn">Set alert</button>
          {msg && <p className={`small ${msg.ok ? '' : 'error'}`} role="status">{msg.text}</p>}
        </form>
      )}
    </span>
  )
}

function WatchButton({ symbol, exchange }) {
  const { email } = useAuth()
  const list = useApi(email ? '/api/watchlist' : null)
  const saved = list.data?.some((w) => w.symbol === symbol && w.exchange === exchange)
  if (!email) return <Link className="btn light" to="/login">☆ Watch</Link>
  async function toggle() {
    if (saved) await api(`/api/watchlist/${exchange}/${encode(symbol)}`, { method: 'DELETE' })
    else await api('/api/watchlist', { method: 'POST', body: { symbol, exchange } })
    list.reload()
  }
  return <button className="btn light" onClick={toggle} aria-pressed={!!saved}>{saved ? '★ Watching' : '☆ Watch'}</button>
}

// Ring gauge for the score out of 100
function Gauge({ value }) {
  const r = 52, c = 2 * Math.PI * r
  return (
    <svg viewBox="0 0 120 120" className="gauge" role="img" aria-label={`Score ${value} out of 100`}>
      <circle cx="60" cy="60" r={r} className="gauge-track" />
      <circle cx="60" cy="60" r={r} className="gauge-fill" strokeDasharray={`${(c * (value ?? 0)) / 100} ${c}`} />
    </svg>
  )
}

function Health({ h }) {
  if (!h) return null
  return (
    <>
      <div className="score">
        <div className="gauge-wrap"><Gauge value={h.score} /><b>{h.score ?? '—'}</b></div>
        <div>
          <span className={`pill band-${(h.band || '').toLowerCase()}`}>{h.band}</span>
          <p className="muted small">Out of 100, from {h.checks_used} of 9 checks with data available.</p>
        </div>
      </div>
      <ul className="checks">
        {h.checks.map((c) => (
          <li key={c.name}>
            <div className="check-top">
              <b>{c.name}{CHECKS[c.name] && <InfoTip text={CHECKS[c.name]} label={`How ${c.name} is calculated`} />}</b>
              <span>{c.score == null ? 'n/a' : `${c.score}/10`}</span>
            </div>
            <div className="bar"><i style={{ width: `${(c.score ?? 0) * 10}%` }} /></div>
            <p className="muted small">{c.value ? `${c.value} — ` : ''}{c.explanation}</p>
          </li>
        ))}
      </ul>
    </>
  )
}

function Prediction({ p }) {
  if (!p) return null
  if (!p.available) return <p className="muted">{p.reason}</p>
  const m = p.model_metrics
  const up = p.direction === 'up'
  const pct = Math.round((up ? p.prob_up : 1 - p.prob_up) * 100)
  return (
    <>
      <div className="outlook">
        <span className={`outlook-tile ${up ? 'tile-up' : 'tile-down'}`}>{up ? '▲' : '▼'}</span>
        <div>
          <b>{up ? 'Up' : 'Down'} · {pct}% chance</b>
          <p className="muted small">{p.confidence_label} confidence · next {p.horizon_days} trading days</p>
        </div>
      </div>
      <div className="range-box">
        <span className="muted small">Likely range (80%)</span>
        <b>{rupees(p.range.low)} – {rupees(p.range.high)}</b>
        <span className="muted small">from {rupees(p.last_close)} on {p.as_of}</span>
      </div>
      <h3>Main reasons</h3>
      <ul className="list">
        {p.reasons.map((r) => (
          <li key={r.feature} className="tech">
            <span className={`reason-dot ${r.effect === 'up' ? 'tile-up' : 'tile-down'}`}>{r.effect === 'up' ? '▲' : '▼'}</span>
            <span className="row-main"><b>{r.feature}</b><span className="muted small">pushes {r.effect}</span></span>
            <span className="muted">{r.value}</span>
          </li>
        ))}
      </ul>
      <p className="note small">
        <Icon name="shield" size={16} /> Tested on {m.test_period} ({m.stocks} large stocks): right{' '}
        {(m.accuracy * 100).toFixed(1)}% of the time vs {(m.baseline_always_up * 100).toFixed(1)}% for always guessing “up”.
        The 80% range held {(m.range_coverage * 100).toFixed(0)}% of the time.
        {m.accuracy - m.baseline_always_up < 0.01 && ' The direction call does not beat simple guessing yet, so treat it as experimental.'}
      </p>
    </>
  )
}

const SHOWN = 3 // latest stories shown before "Show more"

function News({ n }) {
  const [all, setAll] = useState(false)
  if (!n) return null
  if (!n.items.length) return <p className="muted">No news in the last two weeks.</p>
  const items = all ? n.items : n.items.slice(0, SHOWN)
  return (
    <>
      {n.summary && (
        <div className="ai-summary">
          <p className="ai-label">
            <Icon name="news" size={16} /> AI summary: how the news lined up with the stock
            <InfoTip text={ALGO.news} />
          </p>
          {n.summary.text.map((t) => <p key={t}>{t}</p>)}
          <p className="muted small">Based on FinBERT sentiment and price moves. This shows correlation, not proof of cause.</p>
        </div>
      )}
      {!n.sentiment_available && <p className="muted small">Sentiment scoring is unavailable right now.</p>}
      <ul className="news">
        {items.map((i) => (
          <li key={i.link}>
            <a href={i.link} target="_blank" rel="noreferrer">{i.title}</a>
            <span className="muted small">
              {i.source} · {new Date(i.published).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })}
              {i.sentiment && <span className={`tag tag-${i.sentiment}`}>{i.sentiment}</span>}
            </span>
            <span className="small reaction">
              {i.reaction ? (
                <>Stock that session: <span className={i.reaction.stock_pct >= 0 ? 'up' : 'down'}>{signed(i.reaction.stock_pct)}%</span>
                  {' '}<span className="muted">({signed(i.reaction.vs_nifty)} pts vs Nifty)</span></>
              ) : <span className="muted">Next trading session not yet complete</span>}
            </span>
          </li>
        ))}
      </ul>
      {n.items.length > SHOWN && (
        <button className="btn outline wide show-more" onClick={() => setAll(!all)} aria-expanded={all}>
          {all ? 'Show less' : `Show ${n.items.length - SHOWN} more stories`}
        </button>
      )}
    </>
  )
}

// Splits today's move into market, sector and company-specific parts
function WhyMoved({ w }) {
  if (!w) return null
  const parts = [['Market (Nifty × beta)', w.parts.market], [`Sector (${w.sector || 'unknown'})`, w.parts.sector], ['Company-specific', w.parts.company]]
  const scale = Math.max(...parts.map(([, v]) => Math.abs(v)), 0.5)
  return (
    <>
      <p className="why-total">
        Today <b className={w.today_pct >= 0 ? 'up' : 'down'}>{signed(w.today_pct)}%</b>
        <span className="muted small"> · Nifty {signed(w.nifty_pct)}% · usual daily swing ±{w.typical_pct}%</span>
      </p>
      <ul className="why-parts">
        {parts.map(([label, v]) => (
          <li key={label}>
            <span className="small">{label}</span>
            <span className="why-track" aria-hidden="true">
              <i className={v >= 0 ? 'pos' : 'neg'} style={{ width: `${(Math.abs(v) / scale) * 50}%` }} />
            </span>
            <b className={`small num ${v >= 0 ? 'up' : 'down'}`}>{signed(v)}</b>
          </li>
        ))}
      </ul>
      <p className={`verdict ${w.unusual ? 'verdict-warn' : 'verdict-pending'}`}>{w.verdict}</p>
      {w.news.length > 0 && (
        <>
          <h3>Company news, last 48 hours</h3>
          <ul className="news">
            {w.news.map((i) => (
              <li key={i.link}>
                <a href={i.link} target="_blank" rel="noreferrer">{i.title}</a>
                <span className="muted small">{i.source}{i.sentiment && <span className={`tag tag-${i.sentiment}`}>{i.sentiment}</span>}</span>
              </li>
            ))}
          </ul>
        </>
      )}
      {!w.sector_exact && <p className="muted small">Sector index is the closest match for this company’s industry.</p>}
    </>
  )
}

// Pump-and-dump style warning signs, each shown with its reading
function Risk({ r }) {
  if (!r) return null
  const tone = { Low: 'band-good', Medium: 'band-neutral', High: 'band-weak' }[r.level]
  return (
    <>
      <p className="risk-head"><span className={`pill ${tone}`}>{r.level}</span> <span className="small">{r.flags_raised} of {r.flags.length} warning signs</span></p>
      <ul className="checks">
        {r.flags.map((f) => (
          <li key={f.name}>
            <div className="check-top">
              <span>{f.flagged ? <Icon name="alert" size={14} /> : '✓'} {f.name}<InfoTip text={f.why} /></span>
              <b className={f.flagged ? 'down' : 'muted'}>{f.flagged ? 'Flagged' : 'OK'}</b>
            </div>
            <span className="muted small">{f.detail}</span>
          </li>
        ))}
      </ul>
      <p className="muted small">{r.note}</p>
    </>
  )
}

function About({ f, name }) {
  const [more, setMore] = useState(false)
  if (!f.summary && !f.industry) return null
  return (
    <Card title={`About ${name}`}>
      {f.summary && (
        <>
          <p className={`about-text ${more ? '' : 'clamped'}`}>{f.summary}</p>
          <button className="link-btn" onClick={() => setMore(!more)} aria-expanded={more}>{more ? 'Read less' : 'Read more'}</button>
        </>
      )}
      <dl className="kv two about-facts">
        <div><dt>Sector</dt><dd>{f.sector || '—'}</dd></div>
        <div><dt>Industry</dt><dd>{f.industry || '—'}</dd></div>
        <div><dt>Headquarters</dt><dd>{f.headquarters || '—'}</dd></div>
        <div><dt>Employees</dt><dd>{f.employees != null ? f.employees.toLocaleString('en-IN') : '—'}</dd></div>
        {f.website && <div><dt>Website</dt><dd><a href={f.website} target="_blank" rel="noreferrer">{f.website.replace(/^https?:\/\/(www\.)?/, '')}</a></dd></div>}
      </dl>
      <p className="muted small">Source: Yahoo Finance company profile.</p>
    </Card>
  )
}
