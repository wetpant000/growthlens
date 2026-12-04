// Notifications from your alerts, plus the list of alerts you've set.
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, encode, useApi } from '../api'
import { useAuth } from '../auth.jsx'
import Icon from '../components/icons.jsx'
import { Card, Status } from '../components/ui.jsx'

export const KIND_LABEL = {
  price_above: (a) => `Price rises above ₹${a.threshold?.toLocaleString('en-IN')}`,
  price_below: (a) => `Price falls below ₹${a.threshold?.toLocaleString('en-IN')}`,
  volume_spike: (a) => `Volume reaches ${a.threshold}× its usual level`,
  health_change: () => 'Health Score band changes',
}

// Bell in the header: unread count, polled every minute; shows a device notification for new ones if allowed.
export function NotificationBell() {
  const { email } = useAuth()
  const n = useApi(email ? '/api/notifications' : null, 60_000)
  const unread = n.data?.unread ?? 0
  const seen = useRef(null) // id of the newest notification already shown
  useEffect(() => {
    if (!n.data) return
    const newest = n.data.items[0]
    if (seen.current !== null && newest && newest.id !== seen.current && !newest.read &&
        'Notification' in window && Notification.permission === 'granted') {
      new Notification(newest.title, { body: newest.body, icon: '/icon-192.png' })
    }
    seen.current = newest?.id ?? 0
  }, [n.data])
  if (!email) return null
  return (
    <Link to="/notifications" className="icon-btn bell" aria-label={`Notifications${unread ? `, ${unread} unread` : ''}`}>
      <Icon name="bell" />
      {unread > 0 && <span className="bell-count">{unread > 9 ? '9+' : unread}</span>}
    </Link>
  )
}

export default function Notifications() {
  const { email } = useAuth()
  const notes = useApi(email ? '/api/notifications' : null, 30_000)
  const alerts = useApi(email ? '/api/alerts' : null)
  const [perm, setPerm] = useState(() => ('Notification' in window ? Notification.permission : 'unsupported'))

  useEffect(() => {
    if (notes.data?.unread) api('/api/notifications/read', { method: 'POST' }).catch(() => {})
  }, [notes.data?.unread])

  if (!email) {
    return (
      <div className="narrow">
        <h1 className="page-title">Notifications</h1>
        <div className="empty"><p className="muted">Log in to set alerts on your stocks.</p><Link className="btn" to="/login">Log in</Link></div>
      </div>
    )
  }

  async function remove(id) {
    await api(`/api/alerts/${id}`, { method: 'DELETE' })
    alerts.reload()
  }

  return (
    <div className="narrow">
      <h1 className="page-title">Notifications</h1>
      {perm === 'default' && (
        <div className="note-bar">
          <span>Get a notification on this device when an alert fires (while GrowthLens is open).</span>
          <button className="btn light" onClick={async () => setPerm(await Notification.requestPermission())}>Turn on</button>
        </div>
      )}

      <Card title="Recent">
        <Status loading={notes.loading} error={notes.error}>
          {notes.data?.items.length ? (
            <ul className="list">
              {notes.data.items.map((i) => (
                <li key={i.id} className={i.read ? '' : 'unread'}>
                  <span className="badge tint-blue"><Icon name="bell" size={18} /></span>
                  <span className="row-main">
                    {i.link ? <Link to={i.link}><b>{i.title}</b></Link> : <b>{i.title}</b>}
                    <span className="muted small">{i.body}</span>
                    <span className="muted small">{new Date(i.created_at).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}</span>
                  </span>
                </li>
              ))}
            </ul>
          ) : <p className="muted">No notifications yet. Set an alert from any stock page with the Alert button.</p>}
        </Status>
      </Card>

      <Card title="Your alerts">
        <Status loading={alerts.loading} error={alerts.error}>
          {alerts.data?.length ? (
            <ul className="list">
              {alerts.data.map((a) => (
                <li key={a.id}>
                  <span className="row-main">
                    <Link to={`/stock/${encode(a.symbol)}${a.exchange === 'BSE' ? '?exchange=BSE' : ''}`}><b>{a.symbol}</b></Link>
                    <span className="muted small">{KIND_LABEL[a.kind](a)} · {a.active ? 'Active' : 'Triggered, now off'}</span>
                  </span>
                  <button className="remove" onClick={() => remove(a.id)} aria-label={`Delete alert on ${a.symbol}`}>×</button>
                </li>
              ))}
            </ul>
          ) : <p className="muted">No alerts yet.</p>}
        </Status>
      </Card>
    </div>
  )
}
