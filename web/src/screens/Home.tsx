import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router'
import { ApiError, api, moduleRef, type ModuleInfo, type TranslateOptions } from '../api'
import { useStore } from '../store'
import CobolBot from '../CobolBot'
import Mascot, { type Mood } from '../Mascot'
import FactsPanel from '../FactsPanel'
import ProgramCard from '../ProgramCard'
import { DOES, LINES, planFor, readFiles, toFiles, type Upload } from '../recognised'
import { Chip, ErrorPanel, SCOPE_LINE, buttonClass } from '../ui'

const TONE = { ready: 'pass', subroutine: 'warn', unsupported: 'warn', failed: 'fail' } as const
const ORDER = { ready: 0, subroutine: 1, unsupported: 2, failed: 3 }
/** Programs that run here first, then the subroutine, then those that need CICS, DB2, IMS or MQ. */
export const sortModules = (ms: ModuleInfo[]) => [...ms].sort((a, b) => ORDER[a.status] - ORDER[b.status] || a.id.localeCompare(b.id))

/** The CardDemo files as AWS published them. The server shows some with a compatibility change, and a conversion starts from the original. */
const ORIGINALS = import.meta.glob<string>('../../../samples/*.cbl', { query: '?raw', import: 'default' })

export default function Home() {
  const s = useStore()
  const nav = useNavigate()
  const [busy, setBusy] = useState<'' | 'reading' | 'loading'>('')
  const [err, setErr] = useState<{ at: 'file' | 'list'; error: unknown; retry?: () => void } | null>(null)
  const [find, setFind] = useState('')
  const [over, setOver] = useState(false)
  const [opt, setOpt] = useState<TranslateOptions | null>(null)
  const [hand, setHand] = useState<Upload | null>(null)
  const input = useRef<HTMLInputElement>(null), list = useRef<HTMLUListElement>(null)
  const current = s.modules.find((m) => m.id === s.currentId)
  const q = find.trim().toLowerCase()
  const all = sortModules(s.modules)
  const mods = all.filter((m) => `${m.name} ${m.status} ${DOES[m.id] ?? ''} ${m.reason}`.toLowerCase().includes(q))
  const count = (st: ModuleInfo['status']) => s.modules.filter((m) => m.status === st).length
  const standIn = s.modules.filter((m) => m.status === 'ready' && m.reason.includes('stand-in')).length

  const options = () => api.translateOptions().then(setOpt)
  useEffect(() => { options().catch(() => {}) }, [])
  // The chosen program is always in view in the list. Only the list scrolls, not the page.
  useEffect(() => {
    const row = list.current?.querySelector<HTMLElement>('[aria-pressed=true]')
    if (row && list.current) list.current.scrollTop = Math.max(0, row.offsetTop - list.current.clientHeight / 2)
  }, [s.currentId, s.modules.length])

  /** Compile a program and show it as loaded. The screen stays; nothing here asks the AI model. */
  const bring = async (id: string, compile: () => Promise<unknown>, byItself: boolean) => {
    setBusy('loading')
    await compile()
    s.selectModule(id)
    const { source } = await api.source()
    if (moduleRef.id === id) s.setLoaded(source, byItself)
  }

  const load = async (id: string, to = '') => {
    setErr(null)
    try {
      await bring(id, () => api.loadSample(id), false)
      if (to) nav(to)
    } catch (error) { setErr({ at: 'list', error, retry: () => load(id, to) }) } finally { setBusy('') }
  }

  const open = async (files: File[]) => {
    if (!files.length || busy) return
    setBusy('reading'); setErr(null); setHand(null)
    try {
      const got = await readFiles(files, s.upload)
      const what = await api.recognise(got.name, got.source, got.copybooks)
      const plan = planFor(what), id = what.module ?? ''
      const up: Upload = { ...got, what, before: s.upload?.before ?? s.currentId, wasLoaded: localStorage.getItem('lg.module.' + id) === '1' }
      s.setUpload(up)
      if (plan === 'load' && (s.modules.find((m) => m.id === id)?.status ?? 'ready') === 'ready') await bring(id, () => api.loadSample(id), true)
      else if (plan === 'load') s.selectModule(id)
      else if (plan === 'upload') await bring(id, () => api.upload(toFiles(got)), true)
      if (!what.module || plan === 'upload') s.refreshModules()
    } catch (error) { setErr({ at: 'file', error, retry: () => open(files) }) } finally { setBusy('') }
  }
  const undo = () => {
    const u = s.upload!
    if (u.wasLoaded) s.selectModule(u.before)
    else s.unload(u.before)
    s.setUpload(null); setErr(null)
  }
  const pick = (id: string) => { s.setUpload(null); setHand(null); setErr(null); s.selectModule(id) }

  /** A program picked by hand goes to Convert code too, so its file is read and recognised like an upload. */
  const askConvert = async () => {
    setErr(null)
    const id = s.currentId
    try {
      if (!opt) await options()
      const own = ORIGINALS[`../../../samples/${id}.cbl`]
      const source = own ? await own() : (await api.source()).source
      const what = await api.recognise(`${id}.cbl`, source, {})
      if (moduleRef.id === id) setHand({ name: `${id}.cbl`, source, copybooks: {}, what, before: id, wasLoaded: true })
    } catch (error) { setErr({ at: 'file', error, retry: askConvert }) }
  }
  const convert = (to: string) => {
    const p = s.upload ?? hand
    if (!p) return
    s.setHandover({ name: p.name, source: p.source, copybooks: p.copybooks, what: p.what, to })
    nav('/translate')
  }

  // The answer to an upload comes into view on a small screen.
  const answer = useRef<HTMLDivElement>(null)
  useEffect(() => { if (s.upload && !busy) answer.current?.querySelector('[data-answer]')?.scrollIntoView({ block: 'nearest' }) }, [s.upload, busy])
  const drop = useRef<HTMLElement>(null)
  useEffect(() => { if (err?.at === 'file') drop.current?.scrollIntoView({ block: 'nearest' }) }, [err])

  const plan = s.upload && planFor(s.upload.what)
  const mood: Mood = busy ? 'reading' : err || plan === 'stuck' || plan === 'language' ? 'worried' : s.upload || s.moduleLoaded ? 'happy' : 'idle'
  const refusedFile = err?.at === 'file' && err.error instanceof ApiError && err.error.code === 'invalid_input' ? err.error.message : ''

  const loadButton = current?.status === 'ready' && (
    <div className="space-y-1.5">
      <button onClick={() => { s.setUpload(null); load(s.currentId, '/analysis') }} disabled={!!busy}
        className={`w-full h-11 px-4 rounded-md border font-mono font-semibold disabled:opacity-40 disabled:cursor-not-allowed ${s.moduleLoaded ? 'border-rule hover:bg-elevated' : 'border-accent-dark bg-accent text-surface hover:bg-accent-dark'}`}>
        {busy === 'loading' ? 'Loading and compiling…' : s.moduleLoaded ? `Reload ${s.currentId}` : <>Load {s.currentId} <span aria-hidden="true">→</span></>}
      </button>
      <p className={`text-sm ${s.moduleLoaded ? 'text-pass font-semibold' : 'text-muted'}`}>{s.moduleLoaded ? `${s.currentId} is loaded and compiled` : 'Compiles it and opens Analysis, which asks ' + s.ai}</p>
    </div>
  )

  return (
    <div className="px-4 lg:px-7 pt-7 pb-10 max-w-[1240px] space-y-6">
      <header>
        <Chip tone="accent">AWS CARDDEMO · GNUCOBOL VERIFICATION</Chip>
        <h1 className="mt-2 text-4xl lg:text-[2.95rem] leading-[1.15]">Test the COBOL before you change it</h1>
        <p className="text-base mt-2 text-muted">{s.ai} suggests inputs. The original program, run on GnuCOBOL, decides every expected output.</p>
        <p className="text-[13px] text-muted mt-1.5">{SCOPE_LINE}</p>
      </header>

      <section ref={drop} aria-label="Upload a program" className="scroll-my-3 border border-rule rounded-lg bg-surface">
        <label onDragOver={(e) => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)}
          onDrop={(e) => { e.preventDefault(); setOver(false); open(Array.from(e.dataTransfer.files)) }}
          className={`m-2 px-4 py-2.5 flex flex-wrap items-center gap-x-5 gap-y-3 border border-dashed rounded-md focus-within:outline-2 focus-within:outline-accent focus-within:outline-offset-2 ${busy ? 'opacity-70' : 'cursor-pointer hover:bg-tint'} ${over ? 'border-accent bg-tint' : 'border-rule'}`}>
          <Mascot mood={mood} className="w-20 h-20 shrink-0" />
          <span className="min-w-0 flex-1 basis-60">
            <span className="block text-xl font-semibold leading-7">Upload your program</span>
            <span className="block text-sm text-muted mt-0.5">Drop it here with its copybooks. LegacyGuard says which program it is.</span>
          </span>
          <span className={buttonClass('secondary')}>{busy === 'reading' ? 'Recognising the program…' : busy ? 'Loading and compiling…' : 'Choose files (.cbl, .cpy)'}</span>
          <input ref={input} type="file" multiple className="sr-only" disabled={!!busy} aria-label="Choose a program and its copybooks" onChange={(e) => { open(Array.from(e.target.files ?? [])); e.target.value = '' }} />
        </label>
          {refusedFile ? <div className="mx-3 mb-3 border-l-4 border-l-fail bg-fail-bg px-3 py-2 text-sm" role="alert"><b className="text-fail">This file cannot be used.</b> {refusedFile}</div>
              : err?.at === 'file' && <div className="mx-3 mb-3"><ErrorPanel error={err.error} onRetry={err.retry} /></div>}
        <p className="mx-4 mb-3 text-[13px] text-muted">
              {s.ai === 'Ollama'
                ? `Analysis and test ideas use ${s.health?.models?.generation ?? 'a local model'} through Ollama on this machine or its private network. The source is not sent to a cloud service.`
                : 'Uploading does not use Gemini. Analysis, test ideas and conversion send the source to Google Gemini on a free tier, so upload only code you are allowed to share.'}
        </p>
      </section>

      <div ref={answer} className="scroll-my-4"><ProgramCard key={s.upload ? `${s.upload.name} ${s.upload.source.length} ${s.upload.what.match}` : s.currentId} upload={s.upload} id={s.currentId} loaded={s.moduleLoaded} busy={busy} opt={opt} load={loadButton}
            info={s.modules.find((m) => m.id === (s.upload ? s.upload.what.module : s.currentId))} hand={hand && { what: hand.what, length: hand.source.length }}
            onTest={() => s.moduleLoaded ? nav('/analysis') : load(s.currentId, '/analysis')} onConvert={convert} onAskConvert={askConvert}
            onOriginal={() => { const id = s.upload!.what.module!; s.setUpload(null); load(id) }} onUndo={undo} onAnother={() => input.current?.click()} /></div>
      {err?.at === 'list' && <ErrorPanel error={err.error} onRetry={err.retry} />}

      <section aria-label="Pick a program by hand">
        <div className="flex items-end gap-x-6 gap-y-2 flex-wrap mb-2.5">
          <div className="flex-1 basis-96">
            <h2 className="text-xl font-semibold">Or pick a CardDemo program</h2>
            {s.modules.length > 0 && <p className="text-sm text-muted">{count('ready')} run here on GnuCOBOL. {count('subroutine')} is a subroutine, tested through the program that calls it. {standIn > 0 && `${standIn} need CICS, DB2, IMS or MQ and run on LegacyGuard's stand-in for those, not on a mainframe.`}{count('unsupported') + count('failed') > 0 && ` ${count('unsupported') + count('failed')} cannot run here.`}</p>}
          </div>
          <input type="search" value={find} onChange={(e) => setFind(e.target.value)} placeholder="Find a program…" aria-label="Find a program"
            className="h-9 w-full sm:w-60 px-3 border border-rule rounded-md bg-surface text-sm" />
        </div>
        {s.modulesError && <div className="mb-3"><ErrorPanel error={s.modulesError} onRetry={s.refreshModules} /></div>}
        <div className="border border-rule rounded-lg overflow-hidden bg-surface">
          <div className="flex items-center gap-4 px-4 py-2 bg-elevated border-b border-line text-[13px] font-semibold text-muted" aria-hidden="true">
            <span className="w-32 shrink-0">Program</span><span className="flex-1">Summary</span><span className="w-14 text-right hidden sm:block">Lines</span><span className="w-24 text-right">Status</span>
          </div>
          <ul ref={list} className="relative max-h-[17.5rem] overflow-y-auto divide-y divide-line">
            {q && mods.length === 0 && s.modules.length > 0 && <li className="px-4 py-2.5 text-sm"><b>No program matches “{find}”.</b> These are all of them:</li>}
            {(mods.length ? mods : all).map((m) => <Row key={m.id} m={m} sel={m.id === s.currentId} busy={!!busy} onPick={() => pick(m.id)} />)}
            {q && mods.length > 0 && mods.length < all.length && <li className="px-4 py-2.5 text-sm"><b>{mods.length} {mods.length > 1 ? 'match' : 'matches'} “{find}”.</b> The others:</li>}
            {q && mods.length > 0 && all.filter((m) => !mods.includes(m)).map((m) => <Row key={m.id} m={m} sel={m.id === s.currentId} busy={!!busy} onPick={() => pick(m.id)} />)}
            {s.modules.length === 0 && !s.modulesError && <li className="px-4 py-4 text-muted">Loading programs…</li>}
          </ul>
        </div>
      </section>

      <div className="grid gap-6 xl:grid-cols-2">
        <CobolBot load={current?.status === 'ready' && !busy ? (to) => load(current.id, to) : null} />
        <FactsPanel />
      </div>
      <p className="text-sm text-muted">
        The programs are from <a className="text-accent underline" href="https://github.com/aws-samples/aws-mainframe-modernization-carddemo" target="_blank" rel="noreferrer">AWS CardDemo</a>, Apache-2.0.
      </p>
    </div>
  )
}

function Row({ m, sel, busy, onPick }: { m: ModuleInfo; sel: boolean; busy: boolean; onPick: () => void }) {
  return (
    <li>
      <button onClick={onPick} disabled={busy} aria-pressed={sel} className={`w-full text-left flex items-center gap-4 px-4 py-2.5 ${sel ? 'bg-tint' : 'hover:bg-elevated/60'}`}>
        <span className="font-mono text-sm font-semibold w-32 shrink-0">{m.name}</span>
        <span className="text-sm min-w-0 flex-1 text-muted">{m.status === 'ready' ? DOES[m.id] ?? 'Your upload' : m.reason.split('\n')[0]}</span>
        <span className="hidden sm:block w-14 text-right font-mono text-[13px] text-muted">{LINES[m.id] ?? ''}</span>
        <span className="w-24 text-right"><Chip tone={TONE[m.status]}>{m.status}</Chip></span>
      </button>
    </li>
  )
}
