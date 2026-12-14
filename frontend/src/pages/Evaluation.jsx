// "How we test": how every algorithm in GrowthLens is evaluated, with the measured results.
import { Link } from 'react-router-dom'
import { useApi } from '../api'
import { Card, Status } from '../components/ui.jsx'

const pct = (x) => `${(x * 100).toFixed(1)}%`
const signedPct = (x) => `${x >= 0 ? '+' : '−'}${Math.abs(x).toFixed(2)}%`

function Verdict({ tone, children }) {
  return <p className={`verdict verdict-${tone}`}>{children}</p>
}

export default function Evaluation() {
  const ev = useApi('/api/evaluation')
  const p = ev.data?.prediction
  const h = ev.data?.health

  return (
    <div className="narrow">
      <h1 className="page-title">How we test our algorithms</h1>
      <p className="muted">
        Every algorithm is judged on data it never saw while it was built, in time order, against a simple baseline.
        We publish the results here, including where an algorithm does not work.
      </p>

      <Card title="Rules for every test">
        <ul className="plain">
          <li><b>No peeking at the future.</b> Each input uses only data available on that day. Tests use later dates than training, never a random shuffle.</li>
          <li><b>Beat a simple baseline.</b> A model only counts as useful if it does better than an obvious rule, such as “always predict up”.</li>
          <li><b>Report failures.</b> Results are shown as measured, even when they are poor.</li>
          <li><b>Don’t tune on the test.</b> Rules are not adjusted after seeing test results, which would make them look better than they are.</li>
        </ul>
      </Card>

      <Status loading={ev.loading} error={ev.error}>
        <Card title="1 · 5-day outlook (LightGBM model)">
          <p><b>What it predicts:</b> whether a stock will be higher in 5 trading days, and an 80% price range.</p>
          <p><b>How it’s tested:</b> trained on about 9 years of daily data from 48 large NSE stocks, then tested on the most recent
            12 months, which it never saw. A 10-day gap separates training and test data so no 5-day outcome overlaps them.</p>
          {p ? (
            <>
              <dl className="kv">
                <div><dt>Accuracy (direction)</dt><dd>{pct(p.accuracy)}</dd></div>
                <div><dt>Baseline: always “up”</dt><dd>{pct(p.baseline_always_up)}</dd></div>
                <div><dt>AUC (0.5 = guessing)</dt><dd>{p.auc.toFixed(3)}</dd></div>
                <div><dt>80% range held</dt><dd>{pct(p.range_coverage)}</dd></div>
                <div><dt>Test period</dt><dd>{p.test_period}</dd></div>
                <div><dt>Test predictions</dt><dd>{p.test_rows.toLocaleString('en-IN')}</dd></div>
              </dl>
              <Verdict tone={p.accuracy - p.baseline_always_up >= 0.01 ? 'good' : 'warn'}>
                {p.accuracy - p.baseline_always_up >= 0.01
                  ? 'The direction call beats the baseline on unseen data.'
                  : 'The up/down call does not beat simple guessing yet, so the app labels it experimental. '}
                {p.range_coverage >= 0.75 && p.range_coverage <= 0.85
                  ? 'The price range is well calibrated: it held about as often as promised.'
                  : 'The price range is not well calibrated yet.'}
              </Verdict>
            </>
          ) : <p className="muted">Not tested yet: run <code>train_model.py</code>.</p>}
          <p className="muted small"><b>Live track record:</b> every prediction shown in the app is saved before the outcome is known and graded automatically after 5 trading days. See the <Link to="/predictions">Predictions</Link> page.</p>
        </Card>

        <Card title="2 · Stock Health Score">
          <p><b>What it measures:</b> a stock’s current condition across nine checks, as a score out of 100.</p>
          <p><b>How it’s tested:</b> the six price-based checks are recomputed for every past trading day. Every 20 trading days,
            stocks are grouped by score, and we measure how each group did over the next 20 trading days compared with Nifty 50.
            Valuation, financial health and news are left out, because free sources don’t keep their history.</p>
          {h ? (
            <>
              <div className="table-wrap">
                <table className="eval-table">
                  <thead><tr><th>Score band</th><th>Cases</th><th>Avg. vs Nifty, next month</th><th>Beat Nifty</th></tr></thead>
                  <tbody>
                    {h.bands.map((b) => (
                      <tr key={b.band}>
                        <td>{b.band}</td><td className="num">{b.count.toLocaleString('en-IN')}</td>
                        <td className={`num ${b.avg_excess_pct >= 0 ? 'up' : 'down'}`}>{signedPct(b.avg_excess_pct)}</td>
                        <td className="num">{b.beat_nifty_pct}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <dl className="kv">
                <div><dt>Information coefficient</dt><dd>{h.ic_mean >= 0 ? '+' : '−'}{Math.abs(h.ic_mean).toFixed(3)}</dd></div>
                <div><dt>t-statistic</dt><dd>{h.ic_t_stat >= 0 ? '+' : '−'}{Math.abs(h.ic_t_stat).toFixed(2)}</dd></div>
                <div><dt>Period</dt><dd>{h.period}</dd></div>
              </dl>
              <p className="muted small">
                The information coefficient is the rank correlation between score and next-month return across stocks, averaged over
                {' '}{h.snapshots} dates and {h.stocks} stocks. 0 means no link; useful signals are usually around +0.02 to +0.05.
              </p>
              <Verdict tone={h.ic_mean > 0.01 ? 'good' : 'warn'}>
                {h.ic_mean > 0.01
                  ? 'Higher scores were followed by better returns relative to Nifty.'
                  : 'Higher scores were not followed by better returns. Low-scoring large caps actually did slightly better the next month, a known short-term “bounce-back” effect. Read the score as a description of the stock’s condition today, not a forecast.'}
              </Verdict>
            </>
          ) : <p className="muted">Not tested yet: run <code>evaluate_health.py</code>.</p>}
        </Card>
      </Status>

      <Card title="3 · News sentiment (FinBERT)">
        <p><b>What it does:</b> labels each headline positive, negative or neutral.</p>
        <p><b>How it will be tested:</b></p>
        <ul className="plain">
          <li>Two team members independently label about 300 recent Indian business headlines. Their agreement is measured with Cohen’s kappa.</li>
          <li>FinBERT’s labels are compared with theirs: overall accuracy, plus precision and recall for each label.</li>
          <li>An event study checks whether stocks moved more against Nifty on days with clearly positive or negative news than on neutral days.</li>
        </ul>
        <Verdict tone="pending">Not measured yet. FinBERT was trained on English financial news from outside India, so Indian headlines may score less accurately.</Verdict>
      </Card>

      <Card title="4 · AI news summary">
        <p><b>What it does:</b> combines the sentiment labels with each story’s price reaction in plain sentences.</p>
        <p><b>How it will be tested:</b> a sample of 30 summaries is checked against the raw price data and headlines. Every number
          must match, and each conclusion must follow from the numbers. It is written by fixed rules, not a chatbot, so it cannot invent facts.</p>
        <Verdict tone="pending">Spot check planned. It shows correlation, not proof that news caused a move.</Verdict>
      </Card>

      <Card title="5 · Top movers and volume shockers">
        <p><b>What it does:</b> ranks 88 large NSE stocks by today’s change and by volume against their 20-day average. It describes, it doesn’t predict.</p>
        <p><b>How it will be tested:</b> on 10 trading days, the lists are compared with NSE’s own published top gainers and losers for the same stocks.</p>
        <Verdict tone="pending">Spot check planned.</Verdict>
      </Card>
    </div>
  )
}
