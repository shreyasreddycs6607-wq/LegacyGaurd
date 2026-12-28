import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router'
import { ApiError, api, moduleRef, type ModuleInfo, type TranslateOptions } from '../api'
import { useStore } from '../store'
import CobolBot from '../CobolBot'
import Mascot, { type Mood } from '../Mascot'
import FactsPanel from '../FactsPanel'
import ProgramCard from '../ProgramCard'
import { DOES, planFor, readFiles, toFiles, type Upload } from '../recognised'
import { Chip, ErrorPanel, SCOPE_LINE } from '../ui'

const TONE = { ready: 'pass', subroutine: 'neutral', unsupported: 'warn', failed: 'fail' } as const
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

  return (
    <div className="px-4 lg:px-8 pt-6 pb-10 max-w-[1900px]">
      <h1 className="text-3xl lg:text-[2.6rem] font-semibold leading-[1.1]">Test the COBOL before you change it</h1>
      <p className="text-lg mt-2 max-w-[80ch]">{s.ai} suggests inputs. The original program, run on GnuCOBOL, decides every expected output.</p>
      <p className="text-sm text-muted mt-1">{SCOPE_LINE}</p>

      <div className="mt-5 flex flex-col gap-5 xl:grid xl:grid-cols-2 xl:gap-6">
        <div className="contents xl:flex xl:flex-col xl:gap-6 xl:min-w-0">
          <section ref={drop} aria-label="Upload a program" className="scroll-my-3 border border-rule bg-surface">
            <label onDragOver={(e) => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)}
              onDrop={(e) => { e.preventDefault(); setOver(false); open(Array.from(e.dataTransfer.files)) }}
              className={`m-3 px-4 py-5 flex items-center gap-5 border-2 border-dashed rounded-[4px] focus-within:outline-2 focus-within:outline-accent focus-within:outline-offset-2 ${busy ? 'opacity-70' : 'cursor-pointer hover:bg-tint'} ${over ? 'border-accent bg-tint' : 'border-rule'}`}>
              <Mascot mood={mood} className="w-24 h-24 sm:w-32 sm:h-32 shrink-0" />
              <span className="min-w-0">
                <span className="block font-display text-2xl font-semibold leading-7">Upload your program</span>
                <span className="block text-[15px] mt-1">Drop it here with its copybooks. LegacyGuard says which program it is.</span>
                <span className="mt-3 inline-flex h-10 px-5 items-center rounded-[4px] bg-accent text-surface font-semibold">{busy === 'reading' ? 'Recognising the program…' : busy ? 'Loading and compiling…' : 'Choose files'}</span>
                <input ref={input} type="file" multiple className="sr-only" disabled={!!busy} aria-label="Choose a program and its copybooks" onChange={(e) => { open(Array.from(e.target.files ?? [])); e.target.value = '' }} />
              </span>
            </label>
            {refusedFile ? <div className="mx-3 mb-3 border-l-4 border-l-fail bg-fail-bg px-3 py-2 text-sm" role="alert"><b className="text-fail">This file cannot be used.</b> {refusedFile}</div>
              : err?.at === 'file' && <div className="mx-3 mb-3"><ErrorPanel error={err.error} onRetry={err.retry} /></div>}
            <p className="mx-3 mb-3 text-sm border-l-4 border-warn pl-3">
              {s.ai === 'Ollama'
                ? `Analysis and test ideas use ${s.health?.models?.generation ?? 'a local model'} through Ollama on this machine or its private network. The source is not sent to a cloud service.`
                : 'Uploading does not use Gemini. Analysis, test ideas and conversion send the source to Google Gemini on a free tier, so upload only code you are allowed to share.'}
            </p>
          </section>

          <div ref={answer}><ProgramCard key={s.upload ? `${s.upload.name} ${s.upload.source.length} ${s.upload.what.match}` : s.currentId} upload={s.upload} id={s.currentId} loaded={s.moduleLoaded} busy={busy} opt={opt}
            info={s.modules.find((m) => m.id === (s.upload ? s.upload.what.module : s.currentId))} hand={hand && { what: hand.what, length: hand.source.length }}
            onTest={() => s.moduleLoaded ? nav('/analysis') : load(s.currentId, '/analysis')} onConvert={convert} onAskConvert={askConvert}
            onOriginal={() => { const id = s.upload!.what.module!; s.setUpload(null); load(id) }} onUndo={undo} onAnother={() => input.current?.click()} /></div>
          <div className="order-4 xl:order-none xl:flex-1"><CobolBot load={current?.status === 'ready' && !busy ? (to) => load(current.id, to) : null} /></div>
        </div>

        <div className="contents xl:flex xl:flex-col xl:gap-6 xl:min-w-0">
          <section aria-label="Pick a program by hand" className="order-3 xl:order-none border border-rule bg-surface flex flex-col xl:flex-1 min-w-0">
            <header className="px-4 pt-3 pb-3 border-b border-line">
              <div className="flex items-center gap-x-4 gap-y-2 flex-wrap">
                <h2 className="text-2xl font-semibold flex-1 whitespace-nowrap">Or pick a CardDemo program</h2>
                <input type="search" value={find} onChange={(e) => setFind(e.target.value)} placeholder="Find a program" aria-label="Find a program"
                  className="h-9 w-full sm:w-52 px-3 border border-rule rounded-[3px] bg-surface text-sm" />
              </div>
              {s.modules.length > 0 && <p className="text-sm text-muted mt-1.5">{count('ready')} run here on GnuCOBOL. {count('subroutine')} is a subroutine, tested through the program that calls it. {standIn > 0 && `${standIn} need CICS, DB2, IMS or MQ and run on LegacyGuard's stand-in for those, not on a mainframe.`}{count('unsupported') + count('failed') > 0 && ` ${count('unsupported') + count('failed')} cannot run here.`}</p>}
            </header>
            {s.modulesError && <div className="p-3"><ErrorPanel error={s.modulesError} onRetry={s.refreshModules} /></div>}
            <div className="relative h-80 xl:h-auto xl:flex-1 xl:min-h-52">
              <ul ref={list} className="greenbar absolute inset-0 overflow-y-auto">
                {q && mods.length === 0 && s.modules.length > 0 && <li className="px-4 py-2.5 text-sm"><b>No program matches “{find}”.</b> These are all of them:</li>}
                {(mods.length ? mods : all).map((m) => <Row key={m.id} m={m} sel={m.id === s.currentId} busy={!!busy} onPick={() => pick(m.id)} />)}
                {q && mods.length > 0 && mods.length < all.length && <li className="px-4 py-2.5 text-sm"><b>{mods.length} {mods.length > 1 ? 'match' : 'matches'} “{find}”.</b> The others:</li>}
                {q && mods.length > 0 && all.filter((m) => !mods.includes(m)).map((m) => <Row key={m.id} m={m} sel={m.id === s.currentId} busy={!!busy} onPick={() => pick(m.id)} />)}
                {s.modules.length === 0 && !s.modulesError && <li className="px-4 py-4 text-muted">Loading programs…</li>}
              </ul>
            </div>
            <footer className="px-4 py-3 border-t border-line space-y-3">
              <div className="flex items-center gap-x-4 gap-y-2 flex-wrap">
                <button onClick={() => { s.setUpload(null); load(s.currentId, '/analysis') }} disabled={!!busy || current?.status !== 'ready'}
                  className="h-12 px-6 rounded-[3px] bg-accent text-surface text-lg font-display font-semibold hover:bg-ink disabled:opacity-40 disabled:cursor-not-allowed">
                  {busy === 'loading' ? 'Loading and compiling…' : s.moduleLoaded ? `Reload ${s.currentId}` : `Load ${s.currentId}`}
                </button>
                <span className={s.moduleLoaded ? 'text-pass font-semibold' : 'text-sm text-muted'}>{s.moduleLoaded ? `${s.currentId} is loaded and compiled` : 'Compiles it and opens Analysis, which asks ' + s.ai}</span>
              </div>
              {err?.at === 'list' && <ErrorPanel error={err.error} onRetry={err.retry} />}
            </footer>
          </section>
          <div className="order-5 xl:order-none"><FactsPanel /></div>
        </div>
      </div>
      <p className="mt-5 text-sm text-muted">
        The programs are from <a className="text-accent underline" href="https://github.com/aws-samples/aws-mainframe-modernization-carddemo" target="_blank" rel="noreferrer">AWS CardDemo</a>, Apache-2.0.
      </p>
    </div>
  )
}

function Row({ m, sel, busy, onPick }: { m: ModuleInfo; sel: boolean; busy: boolean; onPick: () => void }) {
  return (
    <li>
      <button onClick={onPick} disabled={busy} aria-pressed={sel} className={`w-full text-left flex items-center gap-4 px-4 py-2 ${sel ? 'bg-ink text-page' : 'hover:bg-tint'}`}>
        <span className="font-mono font-semibold w-24 shrink-0">{m.name}</span>
        <span className={`text-sm min-w-0 flex-1 ${sel || m.status === 'ready' ? '' : 'text-muted'}`}>{m.status === 'ready' ? DOES[m.id] ?? 'Your upload' : m.reason.split('\n')[0]}</span>
        <Chip tone={TONE[m.status]}>{m.status}</Chip>
      </button>
    </li>
  )
}
