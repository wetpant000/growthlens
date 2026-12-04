import { Link } from 'react-router-dom'
import { api, encode, useApi } from '../api'
import { useAuth } from '../auth.jsx'
import { Card, signed, Status, StockRow } from '../components/ui.jsx'

export default function Watchlist() {
  const { email } = useAuth()
  const list = useApi(email ? '/api/watchlist' : null, 60_000)

  if (!email) {
    return (
      <div className="narrow">
        <h1 className="page-title">Watchlist</h1>
        <Card>
          <div className="empty">
            <p>Log in to save stocks and follow them here.</p>
            <Link className="btn" to="/login">Log in or sign up</Link>
          </div>
        </Card>
      </div>
    )
  }

  async function remove(w) {
    await api(`/api/watchlist/${w.exchange}/${encode(w.symbol)}`, { method: 'DELETE' })
    list.reload()
  }

  return (
    <div className="narrow">
      <h1 className="page-title">Watchlist</h1>
      <WeeklyReport />
      <Card>
        <Status loading={list.loading} error={list.error}>
          {list.data?.length ? (
            <ul className="list">
              {list.data.map((w) => (
                <StockRow key={w.exchange + w.symbol} symbol={w.symbol} exchange={w.exchange}
                  name={`${w.exchange} · ${w.name || ''}`} price={w.price} changePct={w.change_pct}
                  extra={<button className="remove" onClick={() => remove(w)} aria-label={`Remove ${w.symbol}`}>×</button>} />
              ))}
            </ul>
          ) : <p className="muted">Nothing here yet. Open a stock and tap ☆ Watch.</p>}
        </Status>
      </Card>
    </div>
  )
}

// "This week" report card: the watchlist's last 5 trading sessions vs Nifty 50
export function WeeklyReport() {
  const r = useApi('/api/report/weekly')
  const d = r.data
  if (!d || d.watchlist_pct == null) return null
  const best = d.stocks[0], worst = d.stocks[d.stocks.length - 1]
  const beat = d.watchlist_pct >= d.nifty_pct
  const day = (s) => new Date(s).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })
  return (
    <section className="report">
      <p className="muted small">Your week · {day(d.from)} – {day(d.to)}</p>
      <p className="report-line">
        Your watchlist <b className={d.watchlist_pct >= 0 ? 'up' : 'down'}>{signed(d.watchlist_pct)}%</b>
        {' '}vs Nifty 50 <b className={d.nifty_pct >= 0 ? 'up' : 'down'}>{signed(d.nifty_pct)}%</b>
      </p>
      <p className="small">
        {beat ? 'You beat the market this week.' : 'The market did better this week.'} {d.beat_nifty} of {d.stocks.length} stocks beat Nifty.
        {d.stocks.length > 1 && <> Best: <b>{best.symbol}</b> ({signed(best.week_pct)}%). Weakest: <b>{worst.symbol}</b> ({signed(worst.week_pct)}%).</>}
      </p>
      <p className="muted small">Equal weight per stock, last 5 trading sessions.</p>
    </section>
  )
}
