import { NavLink, Route, Routes } from 'react-router-dom'
import { useAuth } from './auth.jsx'
import Icon from './components/icons.jsx'
import InstallApp from './components/InstallApp.jsx'
import SearchBox from './components/SearchBox.jsx'
import Account from './pages/Account.jsx'
import Compare from './pages/Compare.jsx'
import Evaluation from './pages/Evaluation.jsx'
import Home from './pages/Home.jsx'
import Index from './pages/Index.jsx'
import Login from './pages/Login.jsx'
import MarketNews from './pages/MarketNews.jsx'
import Notifications, { NotificationBell } from './pages/Notifications.jsx'
import Predictions from './pages/Predictions.jsx'
import Privacy from './pages/Privacy.jsx'
import Search from './pages/Search.jsx'
import Sector from './pages/Sector.jsx'
import Sectors from './pages/Sectors.jsx'
import Stock from './pages/Stock.jsx'
import Watchlist from './pages/Watchlist.jsx'
import { useTheme } from './theme.jsx'

// Desktop sidebar shows every section; the phone tab bar shows the ones marked `tab`.
const NAV = [
  { to: '/', label: 'Market', icon: 'home', end: true, tab: true },
  { to: '/search', label: 'Search', icon: 'search', tab: true },
  { to: '/watchlist', label: 'Watchlist', icon: 'star', tab: true },
  { to: '/compare', label: 'Compare', icon: 'compare' },
  { to: '/predictions', label: 'Predictions', icon: 'target', tab: true },
  { to: '/news', label: 'Market news', icon: 'news' },
  { to: '/account', label: 'Account', icon: 'user', tab: true },
]

function Brand() {
  return (
    <NavLink to="/" className="brand" aria-label="GrowthLens home">
      <img src="/icon.svg" alt="" width="34" height="34" />
      <span className="wordmark" aria-hidden="true">GROWTHLENS</span>
    </NavLink>
  )
}

export default function App() {
  const { email } = useAuth()
  const { resolved, setTheme } = useTheme()
  const toggle = () => setTheme(resolved === 'dark' ? 'light' : 'dark')

  return (
    <div className="shell">
      {/* Desktop: sidebar */}
      <aside className="sidebar">
        <Brand />
        <nav>
          {NAV.map((n) => (
            <NavLink key={n.to} to={n.to} end={n.end} className="side-link">
              <Icon name={n.icon} /> {n.label}
            </NavLink>
          ))}
        </nav>
        <div className="side-foot">
          <button className="side-link" onClick={toggle}>
            <Icon name={resolved === 'dark' ? 'sun' : 'moon'} /> {resolved === 'dark' ? 'Light mode' : 'Dark mode'}
          </button>
          <InstallApp className="side-link" />
          <p className="muted small">{email ? `Signed in as ${email}` : 'Not signed in'}</p>
        </div>
      </aside>

      <div className="content">
        {/* Phone: compact header. Desktop: search bar across the top */}
        <header className="topbar">
          <Brand />
          <div className="top-search"><SearchBox /></div>
          <div className="top-actions">
          <NotificationBell />
          <button className="icon-btn theme-btn" onClick={toggle} aria-label={`Switch to ${resolved === 'dark' ? 'light' : 'dark'} mode`}>
            <Icon name={resolved === 'dark' ? 'sun' : 'moon'} />
          </button>
          </div>
        </header>

        <main>
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/search" element={<Search />} />
            <Route path="/stock/:symbol" element={<Stock />} />
            <Route path="/index/:key" element={<Index />} />
            <Route path="/sectors" element={<Sectors />} />
            <Route path="/sector/:key" element={<Sector />} />
            <Route path="/watchlist" element={<Watchlist />} />
            <Route path="/account" element={<Account />} />
            <Route path="/compare" element={<Compare />} />
            <Route path="/predictions" element={<Predictions />} />
            <Route path="/news" element={<MarketNews />} />
            <Route path="/privacy" element={<Privacy />} />
            <Route path="/notifications" element={<Notifications />} />
            <Route path="/how-we-test" element={<Evaluation />} />
            <Route path="/login" element={<Login />} />
            <Route path="*" element={<p className="card">Page not found.</p>} />
          </Routes>
          <p className="disclaimer">
            GrowthLens is an educational and informational tool, not investment advice.
          </p>
        </main>
      </div>

      {/* Phone: bottom tab bar; the active tab becomes a blue tile */}
      <nav className="tabbar">
        {NAV.filter((n) => n.tab).map((n) => (
          <NavLink key={n.to} to={n.to} end={n.end} aria-label={n.label}>
            <span className="tab-icon"><Icon name={n.icon} /></span>
            <span className="tab-label">{n.label}</span>
          </NavLink>
        ))}
      </nav>
    </div>
  )
}
