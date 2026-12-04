// Price chart using TradingView's free Lightweight Charts.
// "line": a clean area line, green if the price rose over the chosen period, red if it fell.
// "candle": candlesticks with 20/50 moving averages and volume.
import { createChart } from 'lightweight-charts'
import { useEffect, useRef } from 'react'
import { useTheme } from '../theme.jsx'

function cssVar(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim()
}

export default function PriceChart({ data, type = 'line' }) {
  const box = useRef(null)
  const { resolved } = useTheme() // redraw with the right colours when the theme changes

  useEffect(() => {
    if (!data?.points?.length || !box.current) return
    const text = cssVar('--muted'), grid = cssVar('--line'), up = cssVar('--up'), down = cssVar('--down')
    const line = type === 'line'
    const chart = createChart(box.current, {
      height: line ? 260 : 300,
      layout: { background: { color: 'transparent' }, textColor: text, fontFamily: 'inherit' },
      grid: { vertLines: { visible: !line, color: grid }, horzLines: { visible: !line, color: grid } },
      timeScale: { timeVisible: data.intraday, secondsVisible: false, borderVisible: false },
      rightPriceScale: { borderVisible: false, visible: !line },
      crosshair: { horzLine: { visible: !line } },
      handleScroll: { vertTouchDrag: false }, // let the page scroll on phones
    })

    if (line) {
      const pts = data.points.map((p) => ({ time: p.time, value: p.close }))
      const rose = pts[pts.length - 1].value >= pts[0].value
      const c = rose ? up : down
      chart.addAreaSeries({ lineColor: c, topColor: `${c}33`, bottomColor: `${c}00`, lineWidth: 2, priceLineVisible: false })
        .setData(pts)
    } else {
      chart.addCandlestickSeries({ upColor: up, downColor: down, wickUpColor: up, wickDownColor: down, borderVisible: false })
        .setData(data.points.map(({ time, open, high, low, close }) => ({ time, open, high, low, close })))
      const volume = chart.addHistogramSeries({ priceScaleId: '', priceFormat: { type: 'volume' } })
      volume.priceScale().applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } })
      volume.setData(data.points.map((p) => ({ time: p.time, value: p.volume, color: p.close >= p.open ? `${up}55` : `${down}55` })))
      for (const [key, color] of [['sma20', cssVar('--chart-a')], ['sma50', cssVar('--primary')]]) {
        const pts = data.points.filter((p) => p[key] != null).map((p) => ({ time: p.time, value: p[key] }))
        if (pts.length) chart.addLineSeries({ color, lineWidth: 2, priceLineVisible: false, lastValueVisible: false }).setData(pts)
      }
    }
    chart.timeScale().fitContent()

    const resize = new ResizeObserver(() => chart.applyOptions({ width: box.current.clientWidth }))
    resize.observe(box.current)
    return () => { resize.disconnect(); chart.remove() }
  }, [data, resolved, type])

  const unit = data?.ma_unit
  return (
    <div>
      <div ref={box} className={`chart ${type}`} role="img" aria-label={`${type === 'line' ? 'Line' : 'Candlestick'} price chart`} />
      {type === 'candle' && unit && (
        <p className="legend">
          <span className="swatch yellow" /> 20-{unit} average <span className="swatch primary" /> 50-{unit} average
        </p>
      )}
    </div>
  )
}
