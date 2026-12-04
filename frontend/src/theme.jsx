// Light / dark / system theme. The choice is saved on the device and applied to <html data-theme>.
import { createContext, useContext, useEffect, useState } from 'react'

const ThemeContext = createContext(null)
const media = window.matchMedia('(prefers-color-scheme: dark)')

function saved() {
  try { return localStorage.getItem('gl_theme') || 'system' } catch { return 'system' }
}

// Applied immediately (not in an effect) so charts read the new colours on their next render.
function apply(pref) {
  const root = document.documentElement
  if (pref === 'system') root.removeAttribute('data-theme')
  else root.setAttribute('data-theme', pref)
  try { localStorage.setItem('gl_theme', pref) } catch { /* storage blocked */ }
}

export function ThemeProvider({ children }) {
  const [pref, setPref] = useState(saved)
  const [systemDark, setSystemDark] = useState(media.matches)

  useEffect(() => {
    const onChange = (e) => setSystemDark(e.matches)
    media.addEventListener('change', onChange)
    return () => media.removeEventListener('change', onChange)
  }, [])

  const resolved = pref === 'system' ? (systemDark ? 'dark' : 'light') : pref

  useEffect(() => {
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', resolved === 'dark' ? '#121019' : '#e0dde2')
  }, [resolved])

  function setTheme(p) {
    apply(p)
    setPref(p)
  }

  return <ThemeContext.Provider value={{ pref, resolved, setTheme }}>{children}</ThemeContext.Provider>
}

export const useTheme = () => useContext(ThemeContext)
