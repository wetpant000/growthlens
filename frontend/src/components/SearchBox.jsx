// Search NSE companies by symbol or name, with a short pause so we don't call the API on every keystroke.
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, encode } from '../api'

export default function SearchBox({ autoFocus }) {
  const [q, setQ] = useState('')
  const [results, setResults] = useState([])
  const navigate = useNavigate()

  useEffect(() => {
    if (!q.trim()) return
    const id = setTimeout(() => {
      api(`/api/search?q=${encodeURIComponent(q.trim())}`).then(setResults).catch(() => setResults([]))
    }, 250)
    return () => clearTimeout(id)
  }, [q])

  function open(symbol) {
    setQ('')
    navigate(`/stock/${encode(symbol)}`)
  }

  return (
    <div className="search">
      <input
        type="search" value={q} autoFocus={autoFocus} onChange={(e) => setQ(e.target.value)}
        placeholder="Search a company, e.g. Reliance or TCS" aria-label="Search stocks"
        onKeyDown={(e) => e.key === 'Enter' && results[0] && open(results[0].symbol)}
      />
      {q.trim() && results.length > 0 && (
        <ul className="results">
          {results.map((r) => (
            <li key={r.symbol}>
              <button onClick={() => open(r.symbol)}>
                <b>{r.symbol}</b> <span className="muted">{r.name}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
