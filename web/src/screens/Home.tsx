import { useState } from 'react'
import { useNavigate } from 'react-router'
import { api, type ModuleInfo } from '../api'
import { useStore } from '../store'
import { Chip, ErrorPanel, SCOPE_LINE } from '../ui'

const TONE = { ready: 'pass', subroutine: 'neutral', unsupported: 'warn', failed: 'fail' } as const
const ORDER = { ready: 0, subroutine: 1, unsupported: 2, failed: 3 }
/** Programs that run here first, then the subroutine, then those that need CICS, DB2, IMS or MQ. */
export const sortModules = (ms: ModuleInfo[]) => [...ms].sort((a, b) => ORDER[a.status] - ORDER[b.status] || a.id.localeCompare(b.id))

export default function Home() {
  const s = useStore()
  const nav = useNavigate()
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<unknown>(null)
  const current = s.modules.find((m) => m.id === s.currentId)
  const mods = sortModules(s.modules)
  const count = (st: ModuleInfo['status']) => s.modules.filter((m) => m.status === st).length
  const ready = count('ready')

  const load = async (m: ModuleInfo) => {
    setBusy(true); setErr(null)
    try {
      await api.loadSample(m.id)
      s.setLoaded((await api.source()).source)
      nav('/analysis')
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
    <div className="px-10 py-8 max-w-4xl">
      <h1 className="text-3xl font-bold">Select a COBOL module to test</h1>
      <p className="text-base text-ink/90 mt-2 max-w-2xl">
        {s.ai} suggests inputs. The original COBOL program, run on GnuCOBOL, decides every expected output.
      </p>
      <p className="text-sm text-muted mt-1.5 max-w-2xl">{SCOPE_LINE}</p>

      <h2 className="text-lg font-semibold mt-8 mb-1">CardDemo programs</h2>
      {s.modules.length > 0 && <p className="text-sm text-muted mb-3">{ready} run here on GnuCOBOL. {count('subroutine')} is a subroutine, tested through the program that calls it. {count('unsupported')} need CICS, DB2, IMS or MQ, which this prototype does not have.</p>}
      <ErrorPanel error={s.modulesError} onRetry={s.refreshModules} />
      <ul className="border-2 border-rule bg-surface rounded-[6px] overflow-y-auto max-h-[28rem]">
        {mods.map((m) => {
          const sel = m.id === s.currentId
          return (
            <li key={m.id}>
              <button onClick={() => s.selectModule(m.id)} aria-pressed={sel}
                className={`w-full text-left flex items-center gap-4 px-5 py-3.5 border-b border-line last:border-b-0 ${sel ? 'bg-ink text-page' : 'hover:bg-page'}`}>
                <span className="font-mono font-semibold text-lg w-40 shrink-0">{m.name}</span>
                <Chip tone={TONE[m.status]}>{m.status}</Chip>
                <span className={`text-sm truncate ${sel ? 'text-page/80' : 'text-muted'}`}>{m.status === 'ready' && !m.reason ? 'Can be tested here' : m.reason.split('\n')[0]}</span>
              </button>
            </li>
          )
        })}
        {s.modules.length === 0 && !s.modulesError && <li className="px-5 py-4 text-muted">Loading programs…</li>}
      </ul>

      {current && current.status !== 'ready' && (
        <div className={`mt-4 border-l-4 px-4 py-3 text-sm bg-surface ${current.status === 'failed' ? 'border-fail' : 'border-warn'}`} role="status">
          <div className="font-semibold">{current.status === 'subroutine' ? `${current.name} is tested through the program that calls it` : `${current.name} cannot run here`}</div>
          <pre className="whitespace-pre-wrap font-mono text-[13px] mt-1">{current.reason}</pre>
        </div>
      )}

      <div className="mt-6 flex items-center gap-5 flex-wrap">
        <button onClick={() => current && load(current)} disabled={busy || current?.status !== 'ready'}
          className="h-14 px-8 rounded-[4px] bg-ink text-page text-lg font-display font-bold hover:bg-accent disabled:opacity-40 disabled:cursor-not-allowed">
          {busy ? 'Loading and compiling…' : s.moduleLoaded ? `Reload ${s.currentId}` : `Load ${s.currentId}`}
        </button>
        {s.moduleLoaded && <span className="text-pass font-semibold text-lg">{s.currentId} is loaded and compiled</span>}
      </div>
      <div className="mt-6 max-w-xl"><ErrorPanel error={err} onRetry={() => current && load(current)} /></div>
      <h2 className="text-lg font-semibold mt-10 mb-1">Your own batch program</h2>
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
      <p className="mt-10 text-sm text-muted max-w-xl">
        The programs are from <a className="text-accent underline" href="https://github.com/aws-samples/aws-mainframe-modernization-carddemo" target="_blank" rel="noreferrer">AWS CardDemo</a>, Apache-2.0.
      </p>
    </div>
  )
}
