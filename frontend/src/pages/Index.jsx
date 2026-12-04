// A market index (Nifty 50, Sensex, sector indices, India VIX): live value, chart and day / 52-week ranges.
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { useApi } from '../api'
import { ALGO } from '../algorithms.js'
import ChartBlock, { RangeBar } from '../components/ChartBlock.jsx'
import Icon from '../components/icons.jsx'
import { Card, LiveStamp, num, signed, Status, StockRow } from '../components/ui.jsx'
import { liveMs } from '../live.js'

export default function Index() {
  const { key } = useParams()
  const navigate = useNavigate()
  const base = `/api/index/${encodeURIComponent(key)}`
  const ov = useApi(base, liveMs(15_000))
  const d = ov.data
  const q = d?.quote

  return (
    <div className="narrow wide-ok">
      <section className="stock-header">
        <div className="stock-top">
          <button className="icon-plain" onClick={() => navigate(-1)} aria-label="Back"><Icon name="back" /></button>
          {d?.sector && <Link className="btn light" to={`/sector/${d.sector}`}>See stocks</Link>}
        </div>
        <Status loading={ov.loading} error={ov.error}>
          {d && (
            <>
              <h1 className="stock-name">{d.name}</h1>
              <p className="price num">{num(q.price)}</p>
              <p className={`price-change num ${q.change_pct >= 0 ? 'up' : 'down'}`}>
                {signed(q.change)} ({signed(q.change_pct)}%) <span className="muted">1D</span>
              </p>
              <p className="muted small stock-meta">
                {key === 'vix' ? 'Expected Nifty volatility over the next 30 days, from option prices' : 'Index points'} · <LiveStamp open={d.status.open} />
              </p>
            </>
          )}
        </Status>
      </section>

      <ChartBlock basePath={base} initialRange="1D" />

      {q && (
        <Card title="Performance" info={ALGO.performance}>
          <RangeBar low={q.day_low} high={q.day_high} value={q.price} lowLabel="Today’s low" highLabel="Today’s high" />
          <RangeBar low={q.year_low} high={q.year_high} value={q.price} lowLabel="52W low" highLabel="52W high" />
          <dl className="kv">
            <div><dt>Open</dt><dd>{num(q.open)}</dd></div>
            <div><dt>Prev. close</dt><dd>{num(q.previous_close)}</dd></div>
            <div><dt>Day change</dt><dd className={q.change >= 0 ? 'up' : 'down'}>{signed(q.change)}</dd></div>
          </dl>
        </Card>
      )}

      <Members indexKey={key} name={d?.name} />
    </div>
  )
}

const FIRST = 10 // members shown before "Show all"

function Members({ indexKey, name }) {
  const m = useApi(`/api/index/${encodeURIComponent(indexKey)}/stocks`, liveMs(30_000))
  const [all, setAll] = useState(false)
  const d = m.data
  const rows = d ? (all ? d.stocks : d.stocks.slice(0, FIRST)) : []
  return (
    <Card title={`Companies in ${name || 'this index'}`}
      right={d?.stocks.length > 0 && <span className="muted small">{d.up} up · {d.down} down</span>}>
      <Status loading={m.loading} error={m.error}>
        {d && (
          <>
            {d.note && <p className="muted small">{d.note}</p>}
            {d.stocks.length > 0 && (
              <>
                <p className="muted small">{d.count} companies, sorted by today’s move.</p>
                <ul className="list dense">
                  {rows.map((r) => (
                    <StockRow key={r.symbol} symbol={r.symbol} name={r.name} price={r.price} changePct={r.change_pct} />
                  ))}
                </ul>
                {d.stocks.length > FIRST && (
                  <button className="btn outline wide show-more" onClick={() => setAll(!all)} aria-expanded={all}>
                    {all ? 'Show fewer' : `Show all ${d.stocks.length} companies`}
                  </button>
                )}
              </>
            )}
          </>
        )}
      </Status>
    </Card>
  )
}
