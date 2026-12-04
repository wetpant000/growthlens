// Shared chart section for stocks and indices: chart, range tabs below it, line/candle toggle, period change.
// Also the low-to-high range bar used in "Performance".
import { useState } from 'react'
import { useApi } from '../api'
import { liveMs } from '../live.js'
import PriceChart from './PriceChart.jsx'
import { num, signed, Status } from './ui.jsx'

const RANGES = ['1D', '1W', '1M', '3M', '6M', '1Y', '5Y']

export default function ChartBlock({ basePath, query = '', initialRange = '1Y' }) {
  const [range, setRange] = useState(initialRange)
  const [type, setType] = useState('line')
  const sep = query ? '&' : '?'
  // the 1-day chart refreshes every 20 s while the market is open
  const chart = useApi(`${basePath}/chart${query}${sep}range=${range}`, range === '1D' ? liveMs(20_000) : 0)
  const pts = chart.data?.points
  // For 1D the header already shows the day's change from yesterday's close; the chart's first minute would disagree.
  const periodChange = range !== '1D' && pts?.length > 1 ? ((pts[pts.length - 1].close / pts[0].close) - 1) * 100 : null

  return (
    <section className="section chart-section">
      <Status loading={chart.loading} error={chart.error}><PriceChart data={chart.data} type={type} /></Status>
      <div className="chart-controls">
        <div className="range-tabs" role="tablist" aria-label="Chart period">
          {RANGES.map((r) => <button key={r} role="tab" aria-selected={r === range} onClick={() => setRange(r)}>{r}</button>)}
        </div>
        <button className="chip-btn" onClick={() => setType(type === 'line' ? 'candle' : 'line')}>
          {type === 'line' ? 'Candles' : 'Line'}
        </button>
      </div>
      {periodChange != null && (
        <p className="muted small">
          {range} change: <span className={periodChange >= 0 ? 'up' : 'down'}>{signed(periodChange)}%</span>
        </p>
      )}
    </section>
  )
}

// Low-to-high bar with a marker at the current value. `fmt` formats the numbers (₹ for stocks, points for indices).
export function RangeBar({ low, high, value, lowLabel, highLabel, fmt = num }) {
  if (low == null || high == null || value == null) return null
  const pct = high > low ? Math.min(100, Math.max(0, ((value - low) / (high - low)) * 100)) : 50
  return (
    <div className="range-bar">
      <div className="range-labels"><span className="muted small">{lowLabel}</span><span className="muted small">{highLabel}</span></div>
      <div className="range-track"><i style={{ left: `${pct}%` }} aria-hidden="true" /></div>
      <div className="range-labels num"><b>{fmt(low)}</b><b>{fmt(high)}</b></div>
    </div>
  )
}

// Tiny intraday line for index tiles, green or red by the day's direction
export function Sparkline({ points, up, width = 120, height = 36 }) {
  if (!points || points.length < 2) return <span className="spark-empty" style={{ height }} />
  const min = Math.min(...points), max = Math.max(...points), span = max - min || 1
  const step = width / (points.length - 1)
  const d = points.map((v, i) => `${(i * step).toFixed(1)},${(height - 2 - ((v - min) / span) * (height - 4)).toFixed(1)}`).join(' ')
  return (
    <svg className={`spark ${up ? 'spark-up' : 'spark-down'}`} viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none"
      width="100%" height={height} aria-hidden="true">
      <polyline points={d} fill="none" strokeWidth="1.6" strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
    </svg>
  )
}
