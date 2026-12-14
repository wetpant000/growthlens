// Settings-style account page: theme, sign-in state, about.
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth.jsx'
import Icon from '../components/icons.jsx'
import { Badge, Card } from '../components/ui.jsx'
import { useTheme } from '../theme.jsx'
import InstallApp from '../components/InstallApp.jsx'

const THEMES = [['light', 'Light', 'sun'], ['dark', 'Dark', 'moon'], ['system', 'Match device', 'phone']]

export default function Account() {
  const { email, logout } = useAuth()
  const { pref, setTheme } = useTheme()
  const navigate = useNavigate()
  const [deleteError, setDeleteError] = useState(null)

  async function deleteAccount() {
    if (!window.confirm('Delete your GrowthLens account? Your watchlist, alerts and notifications are deleted too. This cannot be undone.')) return
    try {
      await api('/api/auth/me', { method: 'DELETE' })
      logout()
      navigate('/')
    } catch (e) { setDeleteError(e.message) }
  }

  return (
    <div className="narrow">
      <h1 className="page-title">Account</h1>

      <Card>
        {email ? (
          <div className="profile">
            <Badge text={email.toUpperCase()} />
            <span className="row-main"><b>{email}</b><span className="muted small">Signed in</span></span>
          </div>
        ) : (
          <div className="empty">
            <p className="muted">Sign in to keep a watchlist across your phone and computer.</p>
            <Link className="btn" to="/login">Log in or sign up</Link>
          </div>
        )}
      </Card>

      <Card title="Appearance">
        <div className="theme-picker" role="radiogroup" aria-label="Theme">
          {THEMES.map(([value, label, icon]) => (
            <button key={value} role="radio" aria-checked={pref === value} onClick={() => setTheme(value)}>
              <Icon name={icon} /> {label}
            </button>
          ))}
        </div>
      </Card>

      <Card>
        <ul className="settings">
          <li><Link to="/watchlist"><Badge text="W" icon="star" /><span>Watchlist</span><Icon name="chevron" size={18} /></Link></li>
          <li><Link to="/search"><Badge text="S" icon="search" /><span>Search stocks</span><Icon name="chevron" size={18} /></Link></li>
          <li><InstallApp className="install-row" /></li>
          <li><Link to="/notifications"><Badge text="N" icon="bell" /><span>Notifications and alerts</span><Icon name="chevron" size={18} /></Link></li>
          <li><Link to="/how-we-test"><Badge text="T" icon="shield" /><span>How we test our algorithms</span><Icon name="chevron" size={18} /></Link></li>
          <li><Link to="/privacy"><Badge text="P" icon="shield" /><span>Privacy policy</span><Icon name="chevron" size={18} /></Link></li>
          <li>
            <div><Badge text="A" icon="info" /><span>About GrowthLens<small className="muted block">
              Educational tool, not investment advice. Data from Yahoo Finance, NSE and Google News.</small></span></div>
          </li>
          {email && (
            <li><button onClick={logout}><Badge text="L" icon="logout" /><span>Log out</span><Icon name="chevron" size={18} /></button></li>
          )}
        </ul>
      </Card>

      {email && (
        <Card title="Delete account">
          <p className="muted small">Permanently deletes your account, watchlist, alerts and notifications.</p>
          <button className="btn outline danger" onClick={deleteAccount}>Delete my account</button>
          {deleteError && <p className="error small" role="alert">{deleteError}</p>}
        </Card>
      )}
    </div>
  )
}
