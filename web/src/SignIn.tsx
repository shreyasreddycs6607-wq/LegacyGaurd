import { createContext, useContext, useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { SIGNED_OUT, USE_FIXTURES, call } from './api'
import Logo from './Logo'
import { saveName } from './screens/modernize/parts'
import PunchCard from './PunchCard'
import { ErrorPanel } from './ui'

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

const BOX = 'h-12 w-full px-3.5 rounded-md border border-rule bg-surface text-base'
const START = '       REVIEWER-ID.   '

/** The sign-in page. The card on it is punched with the reviewer ID while it is typed, never with the password. */
function Door({ enter }: { enter: (s: Session) => void }) {
  const [making, setMaking] = useState(false)
  const [id, setId] = useState(''), [password, setPassword] = useState(''), [code, setCode] = useState('')
  const [busy, setBusy] = useState(false), [err, setErr] = useState<unknown>(null)
  const [seen, setSeen] = useState(false), [caps, setCaps] = useState(false), [read, setRead] = useState(false)
  const send = async (e: FormEvent) => {
    e.preventDefault(); setBusy(true); setErr(null)
    try {
      if (making) await call('POST', '/api/accounts', { id, password, code })
      const s = await call<Session>('POST', '/api/session', { id, password })
      setRead(true)
      setTimeout(() => enter(s), matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 480)
    } catch (x) { setErr(x); setBusy(false) }
  }
  const typed = id.trim().toUpperCase().slice(0, 30)
  return (
    <main className="min-h-screen bg-side grid lg:grid-cols-[1.35fr_1fr]">
      <section className="flex flex-col px-5 pt-6 pb-6 sm:px-10 lg:px-14 lg:py-12">
        <p className="flex items-center gap-3"><Logo className="w-9 h-8 lg:w-11 lg:h-10" /><span className="font-brand text-lg lg:text-xl tracking-wide text-white">LEGACY GUARD</span></p>
        <div className="my-auto w-full max-w-3xl pt-6 lg:py-10">
          <p className="hidden lg:block text-white font-semibold text-5xl leading-[1.08] tracking-tight max-w-xl text-balance">Every decision here is signed.</p>
          <p className="hidden lg:block text-side-text text-lg leading-relaxed mt-5 mb-10 max-w-lg">The rules you approve, the tests you accept and the versions you release are logged under your reviewer ID.</p>
          <div aria-hidden="true" className="[--hole:var(--color-side)]">
            <div className="overflow-hidden px-2 sm:px-4"><div className={read ? 'card-read' : ''}><PunchCard text={typed ? `${START}${typed}.` : '       IDENTIFICATION DIVISION.'} live={typed ? START.length : undefined} /></div></div>
            <div className="h-3 rounded-full bg-black/45 border-b border-side-line" />
          </div>
        </div>
      </section>
      <section className="bg-surface flex rounded-t-2xl lg:rounded-none px-5 py-8 sm:px-10 lg:px-14">
        <form onSubmit={send} className="w-full max-w-sm m-auto space-y-5 max-lg:mt-0">
          <h1 className="text-3xl">{making ? 'Create an account' : 'Sign in'}</h1>
          <label className="block"><span className="block text-sm font-medium mb-1.5">Reviewer ID</span><input className={`${BOX} font-mono uppercase`} required autoFocus maxLength={30} spellCheck={false} autoComplete="username" autoCapitalize="characters" value={id} onChange={(e) => setId(e.target.value)} /></label>
          <div><label htmlFor="password" className="block text-sm font-medium mb-1.5">Password</label>
            <div className="relative"><input id="password" className={`${BOX} pr-16`} required type={seen ? 'text' : 'password'} minLength={making ? 8 : undefined} autoComplete={making ? 'new-password' : 'current-password'} value={password} onChange={(e) => setPassword(e.target.value)} onKeyUp={(e) => setCaps(e.getModifierState('CapsLock'))} onBlur={() => setCaps(false)} />
              <button type="button" aria-label={seen ? 'Hide password' : 'Show password'} className="absolute inset-y-1 right-1 px-3 rounded text-sm font-medium text-accent hover:bg-elevated" onClick={() => setSeen(!seen)}>{seen ? 'Hide' : 'Show'}</button></div>
            {(caps || making) && <p className="text-sm text-muted mt-1.5">{caps ? 'Caps Lock is on.' : 'At least 8 characters.'}</p>}</div>
          {making && <label className="block"><span className="block text-sm font-medium mb-1.5">Creation code</span><input className={`${BOX} font-mono uppercase`} required spellCheck={false} autoComplete="off" value={code} onChange={(e) => setCode(e.target.value)} /><span className="block text-sm text-muted mt-1.5">The person who runs this server has it.</span></label>}
          {err != null && <p role="alert" className="text-sm font-medium text-fail bg-fail-bg border border-fail-border rounded-md px-3.5 py-2.5">{err instanceof Error ? err.message : String(err)}</p>}
          <button disabled={busy} className="h-12 w-full rounded-md bg-accent hover:bg-accent-dark text-surface text-base font-semibold disabled:opacity-60">{busy ? 'One moment…' : making ? 'Create and sign in' : 'Sign in'}</button>
          <p className="text-sm text-muted">{making ? 'You have an ID already? ' : 'No reviewer ID yet? '}<button type="button" className="text-accent font-medium underline" onClick={() => { setMaking(!making); setErr(null) }}>{making ? 'Sign in' : 'Create an account'}</button></p>
        </form>
      </section>
    </main>
  )
}
