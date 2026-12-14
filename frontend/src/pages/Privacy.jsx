// Privacy policy, required for the Google Play listing. Keep it in step with what the backend actually stores.
import { Link } from 'react-router-dom'
import { Card } from '../components/ui.jsx'

const CONTACT = null // set to the team's contact email before publishing on Google Play
const UPDATED = '14 December 2026'

export default function Privacy() {
  return (
    <div className="narrow">
      <h1 className="page-title">Privacy policy</h1>
      <p className="muted small">Last updated {UPDATED}</p>

      <Card title="Summary">
        <p>GrowthLens shows information about Indian stocks. It does not sell your data, show ads, track you across
          other apps, or handle money. You can use it without an account.</p>
      </Card>

      <Card title="What we store if you create an account">
        <ul className="plain">
          <li><b>Email address</b>, to sign you in and send login codes you ask for.</li>
          <li><b>Password</b>, stored only as a one-way bcrypt hash; nobody can read it.</li>
          <li><b>Watchlist, alerts and notifications</b> you create in the app.</li>
          <li><b>Login codes</b>, stored only as a hash and valid for 10 minutes.</li>
        </ul>
        <p>We do not collect your name, phone number, contacts, location, photos or device identifiers.</p>
      </Card>

      <Card title="What is not linked to you">
        <p>Every 5-day forecast the app displays is saved for the public track record. These records contain the stock,
          date and forecast only, never who viewed them.</p>
        <p>Your phone keeps a copy of recent market data and your sign-in token so the app opens quickly. Log out to remove the token.</p>
      </Card>

      <Card title="Services we use">
        <ul className="plain">
          <li><b>Render</b> runs the GrowthLens server, and <b>Neon</b> hosts its database.</li>
          <li><b>Brevo</b> delivers login-code emails, if you choose that sign-in method.</li>
          <li><b>Google</b> confirms your identity if you choose “Continue with Google”.</li>
          <li>Market data comes from Yahoo Finance, NSE and Google News. The server requests it; your device is not identified to them.</li>
        </ul>
        <p>Data travels over encrypted HTTPS connections.</p>
      </Card>

      <Card title="Deleting your account">
        <p>Open <Link to="/account">Account</Link> and tap <b>Delete my account</b>. Your account, watchlist, alerts and
          notifications are deleted immediately and permanently. If you can no longer sign in, email us from the address
          you registered with and we will delete it within 7 days.</p>
      </Card>

      <Card title="Children">
        <p>GrowthLens is meant for people aged 18 and over and is not directed at children.</p>
      </Card>

      <Card title="Contact">
        <p>Questions or deletion requests: {CONTACT ? <a href={`mailto:${CONTACT}`}>{CONTACT}</a> : 'contact address coming soon'}.</p>
      </Card>
    </div>
  )
}
