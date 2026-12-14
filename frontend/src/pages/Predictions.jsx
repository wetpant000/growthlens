// Live track record: every 5-day forecast the app shows is saved, then graded once 5 trading days have passed.
import { Link } from 'react-router-dom'
import { encode, useApi } from '../api'
import { ALGO } from '../algorithms.js'
import { Card, num, Status } from '../components/ui.jsx'

const pct = (x) => (x == null ? '—' : `${x}%`)
const day = (d) => new Date(d).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })

function Outcome({ r }) {
  if (r.hit == null) return <span className="pill">Waiting</span>
  return (
    <span className={`pill ${r.hit ? 'band-good' : 'band-weak'}`}>
      {r.hit ? 'Right' : 'Wrong'}{r.in_range ? ' · in range' : ''}
    </span>
  )
}

export default function Predictions() {
  const tr = useApi('/api/track-record', 120_000)
  const t = tr.data

  return (
    <div className="narrow">
      <h1 className="page-title">Predictions track record</h1>
      <p className="muted">
        Every 5-day outlook GrowthLens shows is saved the moment it is made. After 5 trading days we check it against the
        real closing price, and publish the result here, right or wrong.
      </p>

      <Status loading={tr.loading} error={tr.error}>
        {t && (
          <>
            <Card title="Live score" info={ALGO.trackRecord} right={<Link to="/how-we-test" className="see-all">How we test</Link>}>
              <dl className="kv">
                <div><dt>Forecasts saved</dt><dd>{t.logged}</dd></div>
                <div><dt>Graded</dt><dd>{t.graded}</dd></div>
                <div><dt>Waiting</dt><dd>{t.pending}</dd></div>
                <div><dt>Direction right</dt><dd>{pct(t.accuracy_pct)}</dd></div>
                <div><dt>“Always up” would score</dt><dd>{pct(t.baseline_up_pct)}</dd></div>
                <div><dt>Inside the 80% range</dt><dd>{pct(t.range_hit_pct)}</dd></div>
              </dl>
              {t.graded === 0 ? (
                <p className="verdict verdict-pending">
                  No forecast is old enough to grade yet{t.first_logged ? ` (first saved ${day(t.first_logged)})` : ''}.
                  Results appear 5 trading days after each forecast.
                </p>
              ) : t.graded < 30 ? (
                <p className="verdict verdict-warn">Only {t.graded} graded so far: too few to judge the model. Treat these numbers as early.</p>
              ) : (
                <p className={`verdict ${t.accuracy_pct > t.baseline_up_pct ? 'verdict-good' : 'verdict-warn'}`}>
                  {t.accuracy_pct > t.baseline_up_pct
                    ? 'Beating the “always up” baseline so far.'
                    : 'Not beating the “always up” baseline. We show this rather than hide it.'}
                </p>
              )}
            </Card>

            <Card title="Recent forecasts">
              {t.recent.length ? (
                <ul className="list">
                  {t.recent.map((r) => (
                    <li key={r.symbol + r.exchange + r.as_of}>
                      <Link className="row-main plain-link" to={`/stock/${encode(r.symbol)}${r.exchange === 'BSE' ? '?exchange=BSE' : ''}`}>
                        <b>{r.symbol} <span className={r.direction === 'up' ? 'up' : 'down'}>{r.direction === 'up' ? '▲ up' : '▼ down'}</span></b>
                        <span className="muted small">
                          {day(r.as_of)} · from {num(r.last_close)} · range {num(r.low)}–{num(r.high)}
                          {r.outcome_close != null && ` · closed ${num(r.outcome_close)} on ${day(r.outcome_date)}`}
                        </span>
                      </Link>
                      <Outcome r={r} />
                    </li>
                  ))}
                </ul>
              ) : <p className="muted">Open any stock to see its 5-day outlook; it will appear here.</p>}
            </Card>
          </>
        )}
      </Status>
    </div>
  )
}
