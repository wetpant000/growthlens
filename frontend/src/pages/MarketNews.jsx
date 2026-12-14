// Market-wide headlines from the last 2 days, each labelled positive / negative / neutral by FinBERT.
import { useState } from 'react'
import { useApi } from '../api'
import { ALGO } from '../algorithms.js'
import { Card, Status } from '../components/ui.jsx'

const TOPICS = [['market', 'Markets'], ['economy', 'Economy & RBI'], ['global', 'Global'], ['ipo', 'IPOs']]

function Mood({ items }) {
  const scored = items.filter((i) => i.sentiment)
  if (!scored.length) return null
  const count = (s) => scored.filter((i) => i.sentiment === s).length
  const [pos, neg, neu] = [count('positive'), count('negative'), count('neutral')]
  const w = (n) => `${(n / scored.length) * 100}%`
  return (
    <div className="mood">
      <div className="mood-bar" aria-hidden="true">
        <i className="pos" style={{ width: w(pos) }} /><i className="neu" style={{ width: w(neu) }} /><i className="neg" style={{ width: w(neg) }} />
      </div>
      <p className="small">
        <span className="up">{pos} positive</span> · <span className="muted">{neu} neutral</span> · <span className="down">{neg} negative</span>
        <span className="muted"> of {scored.length} headlines</span>
      </p>
    </div>
  )
}

export default function MarketNews() {
  const [topic, setTopic] = useState('market')
  const n = useApi(`/api/news/market?topic=${topic}`, 10 * 60_000)

  return (
    <div className="narrow">
      <h1 className="page-title">Market news</h1>
      <div className="chips" role="tablist" aria-label="News topic">
        {TOPICS.map(([key, label]) => (
          <button key={key} role="tab" className="chip-btn" aria-selected={topic === key} onClick={() => setTopic(key)}>{label}</button>
        ))}
      </div>
      <Card title="Headlines, last 2 days" info={ALGO.marketNews}>
        <Status loading={n.loading} error={n.error}>
          {n.data && (n.data.items.length ? (
            <>
              <Mood items={n.data.items} />
              <ul className="news">
                {n.data.items.map((i) => (
                  <li key={i.link}>
                    <a href={i.link} target="_blank" rel="noreferrer">{i.title}</a>
                    <span className="muted small">
                      {i.source} · {new Date(i.published).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}
                      {i.sentiment && <span className={`tag tag-${i.sentiment}`}>{i.sentiment}</span>}
                    </span>
                  </li>
                ))}
              </ul>
            </>
          ) : <p className="muted">No headlines right now. Try again in a few minutes.</p>)}
        </Status>
      </Card>
    </div>
  )
}
