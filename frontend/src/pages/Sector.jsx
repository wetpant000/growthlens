// One sector: its NSE index in a blue hero card, then its major stocks sorted by today's move.
import { Link, useNavigate, useParams } from 'react-router-dom'
import { useApi } from '../api'
import Icon from '../components/icons.jsx'
import { Card, num, signed, Status, StockRow } from '../components/ui.jsx'

export default function Sector() {
  const { key } = useParams()
  const navigate = useNavigate()
  const s = useApi(`/api/sectors/${encodeURIComponent(key)}`, 120_000)
  const d = s.data

  return (
    <div className="narrow">
      <section className="hero">
        <div className="hero-top">
          <button className="hero-icon" onClick={() => navigate(-1)} aria-label="Back"><Icon name="back" /></button>
          {d && <span className={`hero-pill ${d.status.open ? 'live' : ''}`}>{d.status.open ? '● Market open' : 'Market closed'}</span>}
        </div>
        <Status loading={s.loading} error={s.error}>
          {d && (
            <>
              <h1 className="hero-title">{d.index_name}</h1>
              <p className="hero-sub">NSE sector index · <Link to={`/index/${key === 'banks' ? 'banknifty' : key}`}>View chart</Link></p>
              <p className="hero-value">{num(d.index?.price)}</p>
              {d.index && (
                <span className={`hero-change ${d.index.change_pct >= 0 ? 'up' : 'down'}`}>{d.index.change_pct >= 0 ? '▲' : '▼'} {signed(d.index.change_pct)}% today</span>
              )}
              <div className="hero-mini two">
                <div><span>Stocks up</span><b>{d.up}</b></div>
                <div><span>Stocks down</span><b>{d.down}</b></div>
              </div>
            </>
          )}
        </Status>
      </section>

      <Card title="Major stocks" right={<span className="muted small">Sorted by today’s move</span>}>
        <Status loading={s.loading} error={s.error}>
          <ul className="list">
            {d?.stocks.map((r) => (
              <StockRow key={r.symbol} symbol={r.symbol} name={r.name} price={r.price} changePct={r.change_pct} />
            ))}
          </ul>
          <p className="muted small">A hand-picked list of large companies in this sector, not the full index.</p>
        </Status>
      </Card>
    </div>
  )
}
