// Compare 2–4 stocks side by side: one-year chart rebased to 100, key numbers, Health Score and the 5-day outlook.
import { createChart } from 'lightweight-charts'
import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api, encode, useApi } from '../api'
import Icon from '../components/icons.jsx'
import { bigRupees, Card, rupees, signed, Status } from '../components/ui.jsx'
import { useTheme } from '../theme.jsx'

const COLORS = ['--series-1', '--series-2', '--series-3', '--series-4']
const cssVar = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim()
const pctOrDash = (x, mult = 1) => (x == null ? '—' : `${(x * mult).toFixed(1)}%`)

// Each row: label, how to show the value, and which way is "better" (for the small marker), if any
const ROWS = [
  ['Price', (s) => rupees(s.price)],
  ['Today', (s) => <span className={s.change_pct >= 0 ? 'up' : 'down'}>{signed(s.change_pct)}%</span>],
  ['1-year return', (s) => <span className={s.return_1y_pct >= 0 ? 'up' : 'down'}>{signed(s.return_1y_pct)}%</span>, 'return_1y_pct', 1],
  ['Volatility (30-day, yearly)', (s) => `${s.volatility_pct}%`, 'volatility_pct', -1],
  ['Market cap', (s) => bigRupees(s.market_cap), 'market_cap', 1],
  ['P/E ratio', (s) => s.pe ?? '—'],
  ['P/B ratio', (s) => s.pb ?? '—'],
  ['ROE', (s) => pctOrDash(s.roe, 100), 'roe', 1],
  ['Debt to equity', (s) => s.debt_to_equity ?? '—', 'debt_to_equity', -1],
  ['Profit margin', (s) => pctOrDash(s.profit_margin, 100), 'profit_margin', 1],
  ['Dividend yield', (s) => (s.dividend_yield != null ? `${s.dividend_yield}%` : '—'), 'dividend_yield', 1],
  ['Health Score', (s) => <span className={`pill band-${s.health.band.toLowerCase()}`}>{s.health.score} · {s.health.band}</span>, null],
  ['5-day outlook', (s) => (s.prediction
    ? <span>{s.prediction.direction === 'up' ? '▲ Up' : '▼ Down'} <span className="muted">({Math.round(s.prediction.prob_up * 100)}% up)</span></span>
    : '—')],
]

function best(stocks, key, dir) {
  const vals = stocks.map((s) => s[key]).filter((v) => v != null)
  if (vals.length < 2) return null
  return dir > 0 ? Math.max(...vals) : Math.min(...vals)
}

function CompareChart({ stocks }) {
  const box = useRef(null)
  const { resolved } = useTheme()
  useEffect(() => {
    if (!box.current || !stocks.length) return
    const chart = createChart(box.current, {
      height: 260,
      layout: { background: { color: 'transparent' }, textColor: cssVar('--muted'), fontFamily: 'inherit' },
      grid: { vertLines: { visible: false }, horzLines: { color: cssVar('--line') } },
      rightPriceScale: { borderVisible: false }, timeScale: { borderVisible: false },
      handleScroll: { vertTouchDrag: false },
    })
    stocks.forEach((s, i) => {
      chart.addLineSeries({ color: cssVar(COLORS[i]), lineWidth: 2, priceLineVisible: false, title: s.symbol }).setData(s.series)
    })
    chart.timeScale().fitContent()
    const ro = new ResizeObserver(() => chart.applyOptions({ width: box.current.clientWidth }))
    ro.observe(box.current)
    return () => { ro.disconnect(); chart.remove() }
  }, [stocks, resolved])
  return <div ref={box} className="chart line" role="img" aria-label="One-year price, rebased to 100" />
}

function Picker({ onPick, disabled }) {
  const [q, setQ] = useState('')
  const [results, setResults] = useState([])
  useEffect(() => {
    if (!q.trim()) return
    const id = setTimeout(() => api(`/api/search?q=${encodeURIComponent(q.trim())}`).then(setResults).catch(() => setResults([])), 250)
    return () => clearTimeout(id)
  }, [q])
  const pick = (s) => { onPick(s); setQ('') }
  return (
    <div className="search">
      <input type="search" value={q} disabled={disabled} onChange={(e) => setQ(e.target.value)}
        placeholder={disabled ? 'Up to 4 stocks' : 'Add a stock, e.g. Infosys'} aria-label="Add a stock to compare"
        onKeyDown={(e) => e.key === 'Enter' && results[0] && pick(results[0].symbol)} />
      {q.trim() && results.length > 0 && (
        <ul className="results">
          {results.map((r) => (
            <li key={r.symbol}><button onClick={() => pick(r.symbol)}><b>{r.symbol}</b> <span className="muted">{r.name}</span></button></li>
          ))}
        </ul>
      )}
    </div>
  )
}

export default function Compare() {
  const [params, setParams] = useSearchParams()
  const picked = (params.get('s') || 'TCS,INFY').split(',').filter(Boolean).slice(0, 4)
  const set = (list) => setParams(list.length ? { s: list.join(',') } : {})
  const res = useApi(picked.length >= 2 ? `/api/compare?symbols=${picked.map(encode).join(',')}` : null)
  const stocks = res.data?.stocks || []

  return (
    <div>
      <h1 className="page-title">Compare stocks</h1>
      <p className="muted">Pick 2 to 4 NSE stocks to see them side by side.</p>

      <div className="compare-picked" aria-label="Stocks being compared">
        {picked.map((s, i) => (
          <span key={s} className="compare-chip">
            <i style={{ background: `var(${COLORS[i]})` }} aria-hidden="true" />{s}
            <button onClick={() => set(picked.filter((x) => x !== s))} aria-label={`Remove ${s}`}>×</button>
          </span>
        ))}
      </div>
      <Picker disabled={picked.length >= 4} onPick={(s) => !picked.includes(s) && set([...picked, s])} />

      {picked.length < 2 ? <p className="muted">Add one more stock to compare.</p> : (
        <Status loading={res.loading} error={res.error}>
          {res.data && (
            <>
              {res.data.missing.length > 0 && <p className="error small">No data for: {res.data.missing.join(', ')}</p>}
              <Card title="One year, rebased to 100" info="Each line starts at 100 a year ago, so you can compare growth even when share prices are very different. 130 means up 30%.">
                <CompareChart stocks={stocks} />
              </Card>
              <Card title="Side by side" info="A small dot marks the best value in rows where higher (or lower) is clearly better. Read it as a starting point, not a verdict.">
                <div className="table-scroll">
                  <table className="compare-table">
                    <thead>
                      <tr>
                        <th scope="col"><span className="sr-only">Measure</span></th>
                        {stocks.map((s, i) => (
                          <th key={s.symbol} scope="col">
                            <Link to={`/stock/${encode(s.symbol)}`}><i style={{ background: `var(${COLORS[i]})` }} aria-hidden="true" />{s.symbol}</Link>
                            <span className="muted small block ellipsis">{s.name}</span>
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {ROWS.map(([label, show, key, dir]) => {
                        const b = key ? best(stocks, key, dir) : null
                        return (
                          <tr key={label}>
                            <th scope="row">{label}</th>
                            {stocks.map((s) => (
                              <td key={s.symbol}>{show(s)}{b != null && s[key] === b && <span className="best" title="Best in this row"> •</span>}</td>
                            ))}
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
                <p className="muted small"><Icon name="info" size={14} /> Information only, not a recommendation to buy or sell.</p>
              </Card>
            </>
          )}
        </Status>
      )}
    </div>
  )
}
