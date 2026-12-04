// Keeps track of who is logged in. The token is stored on the device so the user stays logged in.
import { createContext, useContext, useState } from 'react'
import { api } from './api'

const AuthContext = createContext(null)

function read(key) {
  try { return localStorage.getItem(key) } catch { return null }
}
function write(key, value) {
  try {
    if (value == null) localStorage.removeItem(key)
    else localStorage.setItem(key, value)
  } catch { /* storage blocked, e.g. private mode */ }
}

export function AuthProvider({ children }) {
  const [email, setEmail] = useState(() => (read('gl_token') ? read('gl_email') : null))

  async function enter(mode, credentials) {
    const res = await api(`/api/auth/${mode}`, { method: 'POST', body: credentials })
    write('gl_token', res.token)
    write('gl_email', res.email)
    setEmail(res.email)
  }

  function logout() {
    write('gl_token', null)
    write('gl_email', null)
    setEmail(null)
  }

  return <AuthContext.Provider value={{ email, enter, logout }}>{children}</AuthContext.Provider>
}

export const useAuth = () => useContext(AuthContext)
