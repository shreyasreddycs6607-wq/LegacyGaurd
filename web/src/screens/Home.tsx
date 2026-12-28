import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { api, type ModuleInfo } from '../api'
import { useStore } from '../store'
import CobolBot from '../CobolBot'
import PunchCard from '../PunchCard'
import { Chip, ErrorPanel, SCOPE_LINE } from '../ui'

const TONE = { ready: 'pass', subroutine: 'neutral', unsupported: 'warn', failed: 'fail' } as const
const ORDER = { ready: 0, subroutine: 1, unsupported: 2, failed: 3 }
/** Programs that run here first, then the subroutine, then those that need CICS, DB2, IMS or MQ. */
export const sortModules = (ms: ModuleInfo[]) => [...ms].sort((a, b) => ORDER[a.status] - ORDER[b.status] || a.id.localeCompare(b.id))

/** What each program that runs here does, in a few words. */
export const DOES: Record<string, string> = {
  CBACT01C: 'Reads accounts and writes three extract files', CBACT02C: 'Lists every card', CBACT03C: 'Lists card to account links',
  CBACT04C: 'Calculates monthly interest', CBCUS01C: 'Lists every customer', CBTRN01C: 'Checks the day\'s transactions',
  CBTRN02C: 'Posts the day\'s transactions', CBTRN03C: 'Prints the transaction report', CBSTM03A: 'Prints account statements',
  CBEXPORT: 'Exports customers, accounts and cards', CBIMPORT: 'Imports the export file', COBSWAIT: 'Waits for a set time', CSUTLDTC: 'Checks that a date is valid',
  COSGN00C: 'Sign-on screen', COMEN01C: 'Main menu', COADM01C: 'Administrator menu', COACTVWC: 'Shows an account', COACTUPC: 'Changes an account',
  COBIL00C: 'Pays an account\'s balance', COCRDLIC: 'Lists credit cards', COCRDSLC: 'Shows a credit card', COCRDUPC: 'Changes a credit card',
  CORPT00C: 'Asks for a transaction report', COTRN00C: 'Lists transactions', COTRN01C: 'Shows a transaction', COTRN02C: 'Adds a transaction',
  COUSR00C: 'Lists users', COUSR01C: 'Adds a user', COUSR02C: 'Changes a user', COUSR03C: 'Deletes a user',
  COTRTLIC: 'Lists transaction types (DB2)', COTRTUPC: 'Changes transaction types (DB2)', COBTUPDT: 'Updates transaction types from a file (DB2)',
  COPAUA0C: 'Approves or declines card payments (MQ, IMS)', COPAUS0C: 'Lists pending authorisations (IMS)', COPAUS1C: 'Shows an authorisation (IMS)',
  COPAUS2C: 'Reports a payment as fraud (DB2)', CBPAUP0C: 'Deletes expired authorisations (IMS)', DBUNLDGS: 'Unloads the authorisations (IMS)',
  PAUDBUNL: 'Unloads the authorisations to files (IMS)', PAUDBLOD: 'Loads the authorisations (IMS)', COACCT01: 'Answers account requests (MQ)',
  CODATE01: 'Answers date requests (MQ)',
}

export default function Home() {
  const s = useStore()
  const nav = useNavigate()
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<unknown>(null)
  const [find, setFind] = useState('')
  const current = s.modules.find((m) => m.id === s.currentId)
  const q = find.trim().toLowerCase()
  const mods = sortModules(s.modules).filter((m) => `${m.name} ${m.status} ${DOES[m.id] ?? ''} ${m.reason}`.toLowerCase().includes(q))
  const count = (st: ModuleInfo['status']) => s.modules.filter((m) => m.status === st).length
  const ready = count('ready')
  const standIn = s.modules.filter((m) => m.status === 'ready' && m.reason.includes('stand-in')).length

  const load = async (m: ModuleInfo, to = '/analysis') => {
    setBusy(true); setErr(null)
    try {
      await api.loadSample(m.id)
      s.setLoaded((await api.source()).source)
      nav(to)
    } catch (e) { setErr(e) } finally { setBusy(false) }
  }

  const upload = async (files: File[]) => {
    setBusy(true); setErr(null)
    try {
      const r = await api.upload(files)
      s.refreshModules(); s.selectModule(r.module_id)
      s.setLoaded((await api.source()).source)
      nav('/analysis')
    } catch (e) {
      setErr(e); s.refreshModules()
      // Same PROGRAM-ID as a bundled CardDemo program: select that one, ready to load.
      const id = /^([\w-]+) is a bundled CardDemo program/.exec(e instanceof Error ? e.message : '')?.[1]
      if (id) s.selectModule(id)
    } finally { setBusy(false) }
  }

  return (
    <div className="px-4 lg:px-10 py-8 max-w-[1500px]">
      <h1 className="text-4xl lg:text-5xl font-semibold leading-[1.08] max-w-[18ch]">Test the COBOL before you change it</h1>
      <p className="text-lg mt-3 max-w-[62ch]">
        {s.ai} suggests inputs. The original program, run on GnuCOBOL, decides every expected output.
      </p>
      <p className="text-sm text-muted mt-2 max-w-[80ch]">{SCOPE_LINE}</p>

      <div className="mt-8 grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)] gap-8 items-start">
        <div className="xl:order-2">
          <PunchCard text={`       PROGRAM-ID.    ${s.currentId}.`} />
          <div className="mt-5 flex items-center gap-5 flex-wrap">
            <button onClick={() => current && load(current)} disabled={busy || current?.status !== 'ready'}
              className="h-14 px-8 rounded-[3px] bg-accent text-surface text-lg font-display font-semibold hover:bg-ink disabled:opacity-40 disabled:cursor-not-allowed">
              {busy ? 'Loading and compiling...' : s.moduleLoaded ? `Reload ${s.currentId}` : `Load ${s.currentId}`}
            </button>
            <span className={`text-base ${s.moduleLoaded ? 'text-pass font-semibold' : 'text-muted'}`}>
              {s.moduleLoaded ? `${s.currentId} is loaded and compiled` : current?.status === 'ready' ? DOES[s.currentId] : ''}
            </span>
          </div>
          {current && current.status !== 'ready' && (
            <div className={`mt-4 border-l-4 px-4 py-3 text-sm bg-surface ${current.status === 'failed' ? 'border-fail' : 'border-warn'}`} role="status">
              <div className="font-semibold">{current.status === 'subroutine' ? `${current.name} is tested through the program that calls it` : `${current.name} cannot run here`}</div>
              <pre className="whitespace-pre-wrap font-mono text-[13px] mt-1">{current.reason}</pre>
            </div>
          )}
          {current?.status === 'ready' && current.reason && <p className="mt-3 text-sm text-muted max-w-prose">{current.reason}</p>}
          <div className="mt-4"><ErrorPanel error={err} onRetry={() => current && load(current)} /></div>
          <CobolBot load={current?.status === 'ready' && !busy ? (to) => load(current, to) : null} />
        </div>

        <div className="min-w-0">
          <div className="flex items-end gap-4 flex-wrap">
            <h2 className="text-2xl font-semibold flex-1">CardDemo programs</h2>
            <input type="search" value={find} onChange={(e) => setFind(e.target.value)} placeholder="Find a program" aria-label="Find a program"
              className="h-9 w-52 px-3 border border-rule rounded-[3px] bg-surface text-sm" />
          </div>
          {s.modules.length > 0 && <p className="text-sm text-muted mt-1 mb-3">{ready} run here on GnuCOBOL. {count('subroutine')} is a subroutine, tested through the program that calls it. {standIn > 0 && `${standIn} need CICS, DB2, IMS or MQ and run on LegacyGuard's stand-in for those, not on a mainframe.`}{count('unsupported') > 0 && ` ${count('unsupported')} cannot run here.`}</p>}
          <ErrorPanel error={s.modulesError} onRetry={s.refreshModules} />
          <ul className="greenbar border border-rule bg-surface overflow-y-auto max-h-[30rem]">
            {mods.map((m) => {
              const sel = m.id === s.currentId
              return (
                <li key={m.id}>
                  <button onClick={() => s.selectModule(m.id)} aria-pressed={sel}
                    className={`w-full text-left flex items-center gap-4 px-4 py-2 ${sel ? 'bg-ink text-page' : 'hover:bg-tint'}`}>
                    <span className="font-mono font-semibold w-24 shrink-0">{m.name}</span>
                    <span className={`text-sm truncate flex-1 ${sel || m.status === 'ready' ? '' : 'text-muted'}`}>{m.status === 'ready' ? DOES[m.id] ?? 'Your upload' : m.reason.split('\n')[0]}</span>
                    <Chip tone={TONE[m.status]}>{m.status}</Chip>
                  </button>
                </li>
              )
            })}
            {s.modules.length === 0 && !s.modulesError && <li className="px-5 py-4 text-muted">Loading programs...</li>}
            {s.modules.length > 0 && mods.length === 0 && <li className="px-5 py-4 text-muted">No program matches “{find}”.</li>}
          </ul>
        </div>
      </div>
      <h2 className="text-2xl font-semibold mt-10 mb-1">Your own batch program</h2>
      <p className="text-sm text-muted max-w-2xl">
        Select the program and the copybooks it uses together. LegacyGuard reads its files from its own SELECT and FD entries,
        compiles it, and says exactly what is missing if it cannot run it.
      </p>
      <p className="text-sm max-w-2xl mt-1.5 border-l-4 border-warn pl-3">
        {s.ai === 'Ollama'
          ? `Analysis and test ideas use ${s.health?.models?.generation ?? 'a local model'} through Ollama on this machine or its private network. The source is not sent to a cloud service.`
          : 'Analysis and test ideas send the source to Google Gemini on a free tier. Upload only code you are allowed to share.'}
      </p>
      <label className="mt-3 flex items-center gap-3 text-sm text-muted">
        <span>Program and copybooks</span>
        <input type="file" multiple accept=".cbl,.cob,.cpy,.txt" disabled={busy}
          onChange={(e) => e.target.files?.length && upload(Array.from(e.target.files))}
          className="text-sm file:mr-3 file:h-8 file:px-3 file:rounded-[4px] file:border file:border-rule file:bg-surface file:text-ink file:font-medium hover:file:bg-page" />
      </label>
      <p className="mt-3 text-sm">To turn old code into another language, use <Link className="text-accent underline font-semibold" to="/translate">Convert code</Link>.</p>
      <p className="mt-10 text-sm text-muted max-w-xl">
        The programs are from <a className="text-accent underline" href="https://github.com/aws-samples/aws-mainframe-modernization-carddemo" target="_blank" rel="noreferrer">AWS CardDemo</a>, Apache-2.0.
      </p>
    </div>
  )
}
