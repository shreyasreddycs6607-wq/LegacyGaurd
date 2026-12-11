import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { api, type ModuleInfo } from '../api'
import { useStore } from '../store'
import { Chip, ErrorPanel, SCOPE_LINE } from '../ui'

const WORKFLOW: [string, string][] = [
  ['Supply a module and its inputs', '/'],
  ['Gemini explains the code', '/analysis'],
  ['Gemini proposes tests', '/generate'],
  ['Compile and run on GnuCOBOL', '/generate'],
  ['Inspect evidence and risks', '/analysis'],
  ['Accept, edit or reject each test', '/review'],
  ['Check the translation and repeat the baseline evaluation', '/parity'],
]

const TONE = { ready: 'pass', unsupported: 'warn', failed: 'fail' } as const

export default function Home() {
  const s = useStore()
  const nav = useNavigate()
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<unknown>(null)
  const current = s.modules.find((m) => m.id === s.currentId)

  const load = async (m: ModuleInfo) => {
    setBusy(true); setErr(null)
    try {
      await api.loadSample(m.id)
      s.setLoaded((await api.source()).source)
      nav('/analysis')
    } catch (e) { setErr(e) } finally { setBusy(false) }
  }

  const upload = async (file: File) => {
    setBusy(true); setErr(null)
    try {
      const r = await api.upload(file)
      s.refreshModules(); s.selectModule(r.module_id)
      s.setLoaded((await api.source()).source)
      nav('/analysis')
    } catch (e) { setErr(e); s.refreshModules() } finally { setBusy(false) }
  }

  return (
    <div className="px-12 py-12 max-w-4xl">
      <div className="mb-8 grid gap-3 md:grid-cols-3 text-sm">
        <div className="border border-rule bg-surface p-3"><div className="font-semibold">1. Old code (COBOL)</div><div className="text-muted">Pick a program below, or upload a .cbl file. It runs on GnuCOBOL and sets the expected results.</div></div>
        <div className="border border-rule bg-surface p-3"><div className="font-semibold">2. Tests</div><div className="text-muted">Analysis, generate, review. Accept the tests you trust.</div></div>
        <div className="border border-rule bg-surface p-3"><div className="font-semibold">3. New code (Python)</div><div className="text-muted">On the Parity screen, pick the Python translation. Its file lives in <span className="font-mono">translations/</span>.</div></div>
      </div>
      <p className="text-sm text-muted mb-2">Step 1 of 3</p>
      <h1 className="text-[52px] leading-[1.05] font-bold">Test the old code<br />before anyone touches it.</h1>
      <p className="text-xl mt-6 max-w-2xl leading-snug">
        Gemini suggests inputs. The original COBOL program, run on GnuCOBOL, decides every expected output.
      </p>
      <p className="text-sm text-muted mt-3 max-w-2xl">{SCOPE_LINE}</p>
      <details className="mt-6 text-sm">
        <summary className="cursor-pointer font-semibold">The full workflow, step by step</summary>
        <ol className="mt-2 list-decimal pl-6 space-y-1">
          {WORKFLOW.map(([label, to]) => <li key={label}><Link className="text-accent underline" to={to}>{label}</Link></li>)}
        </ol>
      </details>

      <h2 className="text-2xl font-bold mt-12 mb-3">Pick a program</h2>
      <ErrorPanel error={s.modulesError} onRetry={s.refreshModules} />
      <ul className="border-2 border-rule bg-surface rounded-[6px] overflow-hidden">
        {s.modules.map((m) => {
          const sel = m.id === s.currentId
          return (
            <li key={m.id}>
              <button onClick={() => s.selectModule(m.id)} aria-pressed={sel}
                className={`w-full text-left flex items-center gap-4 px-5 py-3.5 border-b border-line last:border-b-0 ${sel ? 'bg-ink text-page' : 'hover:bg-page'}`}>
                <span className="font-mono font-semibold text-lg w-40 shrink-0">{m.name}</span>
                <Chip tone={TONE[m.status]}>{m.status}</Chip>
                <span className={`text-sm truncate ${sel ? 'text-page/80' : 'text-muted'}`}>{m.status === 'ready' ? 'Can be tested here' : m.reason.split('\n')[0]}</span>
              </button>
            </li>
          )
        })}
        {s.modules.length === 0 && !s.modulesError && <li className="px-5 py-4 text-muted">Loading programs…</li>}
      </ul>

      {current && current.status !== 'ready' && (
        <div className={`mt-4 border-l-4 px-4 py-3 text-sm bg-surface ${current.status === 'failed' ? 'border-fail' : 'border-warn'}`} role="status">
          <div className="font-semibold">{current.name} cannot run here</div>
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
      <label className="mt-8 flex items-center gap-3 text-sm text-muted">
        <span>Or upload a .cbl file</span>
        <input type="file" accept=".cbl,.cob,.txt" disabled={busy} onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])}
          className="text-sm file:mr-3 file:h-8 file:px-3 file:rounded-[4px] file:border file:border-rule file:bg-surface file:text-ink file:font-medium hover:file:bg-page" />
      </label>
      <p className="mt-10 text-sm text-muted max-w-xl">
        CBACT04C is from <a className="text-accent underline" href="https://github.com/aws-samples/aws-mainframe-modernization-carddemo" target="_blank" rel="noreferrer">AWS CardDemo</a>, Apache-2.0. Only open-source code is sent to Gemini.
      </p>
    </div>
  )
}
