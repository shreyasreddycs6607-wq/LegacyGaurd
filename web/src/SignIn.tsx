import { createContext, useContext, useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { SIGNED_OUT, USE_FIXTURES, call } from './api'
import Logo from './Logo'
import { saveName } from './screens/modernize/parts'
import { Button, ErrorPanel } from './ui'

type Session = { login: boolean; id: string | null }
type Me = { id: string | null; signOut: () => void }
const Ctx = createContext<Me>({ id: null, signOut: () => {} })
/** The signed-in reviewer, or no ID when this server has sign-in switched off. */
export const useMe = () => useContext(Ctx)

/** Nothing of the app is loaded before somebody signed in. */
export default function SignIn({ children }: { children: ReactNode }) {
  const [s, setS] = useState<Session | null>(USE_FIXTURES ? { login: false, id: null } : null)
  const [err, setErr] = useState<unknown>(null)
  const enter = (x: Session) => { if (x.id) saveName(x.id); setErr(null); setS(x) }
  const look = () => { call<Session>('GET', '/api/session').then(enter).catch(setErr) }
  useEffect(() => {
    if (!USE_FIXTURES) look()
    const out = () => setS({ login: true, id: null })
    addEventListener(SIGNED_OUT, out)
    return () => removeEventListener(SIGNED_OUT, out)
  }, [])
  if (!s) return <main className="min-h-screen grid place-items-center p-6">{err ? <ErrorPanel error={err} onRetry={look} /> : <p role="status" className="text-muted">Loading…</p>}</main>
  if (s.login && !s.id) return <Door enter={enter} />
  return <Ctx.Provider value={{ id: s.id, signOut: () => { call<Session>('DELETE', '/api/session').then(setS).catch(setErr) } }}>{err != null && <ErrorPanel error={err} />}{children}</Ctx.Provider>
}

const BOX = 'h-11 w-full px-3 rounded-md border border-rule bg-surface text-base'

function Door({ enter }: { enter: (s: Session) => void }) {
  const [making, setMaking] = useState(false)
  const [id, setId] = useState(''), [password, setPassword] = useState(''), [code, setCode] = useState('')
  const [busy, setBusy] = useState(false), [err, setErr] = useState<unknown>(null)
  const send = async (e: FormEvent) => {
    e.preventDefault(); setBusy(true); setErr(null)
    try {
      if (making) await call('POST', '/api/accounts', { id, password, code })
      enter(await call<Session>('POST', '/api/session', { id, password }))
    } catch (x) { setErr(x); setBusy(false) }
  }
  return (
    <main className="min-h-screen bg-side grid place-items-center p-4">
      <div className="w-full max-w-sm">
        <p className="flex items-center justify-center gap-3 mb-6"><Logo className="w-9 h-8" /><span className="font-brand text-lg tracking-wide text-white">LEGACY GUARD</span></p>
        <form onSubmit={send} className="bg-surface rounded-lg p-6 space-y-4">
          <h1 className="text-2xl">{making ? 'Create an account' : 'Sign in'}</h1>
          <label className="block"><span className="block text-sm font-medium mb-1">Reviewer ID</span><input className={BOX} required autoFocus autoComplete="username" autoCapitalize="characters" value={id} onChange={(e) => setId(e.target.value)} /></label>
          <label className="block"><span className="block text-sm font-medium mb-1">Password</span><input className={BOX} required type="password" minLength={making ? 8 : undefined} autoComplete={making ? 'new-password' : 'current-password'} value={password} onChange={(e) => setPassword(e.target.value)} /></label>
          {making && <label className="block"><span className="block text-sm font-medium mb-1">Creation code</span><input className={BOX} required autoComplete="off" value={code} onChange={(e) => setCode(e.target.value)} /></label>}
          {err != null && <p role="alert" className="text-sm font-medium text-fail">{err instanceof Error ? err.message : String(err)}</p>}
          <div className="flex items-center justify-between gap-4"><Button disabled={busy}>{busy ? 'One moment…' : making ? 'Create and sign in' : 'Sign in'}</Button>
            <button type="button" className="text-sm text-accent underline" onClick={() => { setMaking(!making); setErr(null) }}>{making ? 'I have an account' : 'Create an account'}</button></div>
        </form>
      </div>
    </main>
  )
}
