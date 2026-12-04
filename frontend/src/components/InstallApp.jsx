// "Install app" button: appears only when the browser offers installation (Chrome/Edge on Android and desktop).
// On iPhone, users add it with Share → Add to Home Screen, so the button stays hidden there.
import { useEffect, useState } from 'react'
import Icon from './icons.jsx'

let deferred = null // the browser's install prompt, saved until the user taps the button
const listeners = new Set()
window.addEventListener('beforeinstallprompt', (e) => {
  e.preventDefault()
  deferred = e
  listeners.forEach((fn) => fn(true))
})
window.addEventListener('appinstalled', () => { deferred = null; listeners.forEach((fn) => fn(false)) })

export default function InstallApp({ className = '' }) {
  const [available, setAvailable] = useState(!!deferred)
  useEffect(() => { listeners.add(setAvailable); return () => listeners.delete(setAvailable) }, [])
  if (!available) return null
  async function install() {
    deferred.prompt()
    await deferred.userChoice
    deferred = null
    setAvailable(false)
  }
  return <button className={className} onClick={install}><Icon name="download" /> <span>Install GrowthLens app</span></button>
}
