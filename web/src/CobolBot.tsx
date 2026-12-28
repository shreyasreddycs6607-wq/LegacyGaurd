import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { ApiError, api, type BotReply } from './api'
import { Answer } from './Copilot'
import { useStore } from './store'

type Turn = { role: 'user'; text: string } | { role: 'cobolbot'; text: string; reply: BotReply }

export const MAX_QUESTION = 500
/** The first buttons. The server answers these exact words from checked facts, without a model (engine/cobolbot.py). */
export const STARTERS = ['What does CBACT04C do?', 'How do I test a program?', 'Which of the 44 programs work?', 'Show the rounding bug example', 'What can LegacyGuard not do?']
/** These screens show nothing until a program is loaded. */
export const needsProgram = (to: string) => ['/analysis', '/generate', '/review', '/parity', '/trace'].includes(to)

let kept: Turn[] = [] // the conversation outlives a visit to another screen

/** The guide below the Load button: buttons first, typing when they do not fit. `load` loads the chosen program and opens a screen. */
export default function CobolBot({ load }: { load: ((to: string) => void) | null }) {
  const s = useStore()
  const [talk, setTalk] = useState(kept)
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<{ question: string; message: string } | null>(null)
  const log = useRef<HTMLDivElement>(null), asked = useRef<HTMLParagraphElement>(null), box = useRef<HTMLInputElement>(null), panel = useRef<HTMLElement>(null), run = useRef(0)
  const put = (t: Turn[]) => { kept = t; setTalk(t) }

  // Show the last question with its answer below it.
  useEffect(() => { if (log.current && asked.current) log.current.scrollTop = asked.current.offsetTop - 12 }, [talk.length, busy, err])
  // After a click the whole panel comes into view, clear of the Copilot button in the corner.
  useEffect(() => { if (run.current) panel.current?.scrollIntoView({ block: 'nearest' }) }, [talk.length, busy])

  const ask = async (question: string) => {
    question = question.trim()
    if (!question || busy) return
    const mine = ++run.current, before = kept
    setText(''); setErr(null); setBusy(true); put([...before, { role: 'user', text: question }])
    try {
      const reply = await api.cobolbot({ question, history: before.slice(-6).map(({ role, text }) => ({ role, text })) })
      if (mine === run.current) put([...kept, { role: 'cobolbot', text: reply.answer, reply }])
    } catch (e) {
      if (mine === run.current) { put(before); setErr({ question, message: e instanceof ApiError || e instanceof Error ? e.message : String(e) }) }
    } finally { if (mine === run.current) setBusy(false) }
  }
  const clear = () => { run.current++; put([]); setErr(null); setBusy(false); box.current?.focus() }

  const last = talk.at(-1)
  const chips = last?.role === 'cobolbot' ? last.reply.chips : STARTERS
  const pill = 'px-3 py-1.5 rounded-full border border-accent text-accent text-sm font-medium text-left hover:bg-tint disabled:opacity-40'
  return (
    <section ref={panel} aria-label="CobolBot" className="mt-6 border border-rule bg-surface scroll-mt-4 scroll-mb-20">
      <header className="flex items-center gap-3 px-4 py-2 border-b border-line">
        <Mascot thinking={busy} className="w-12 h-12 shrink-0" />
        <div className="flex-1 min-w-0">
          <h2 className="text-xl font-semibold leading-6">CobolBot</h2>
          <p className="text-sm text-muted">Your guide to this website</p>
        </div>
        {(talk.length > 0 || err) && <button onClick={clear} className="text-sm text-accent underline">Clear chat</button>}
      </header>

      <div ref={log} aria-live="polite" className="relative px-4 py-4 space-y-4 overflow-y-auto max-h-96">
        <Said><p className="text-[15px] leading-6">Hi, I'm CobolBot. I can show you what LegacyGuard does and which screen to open next.</p></Said>
        {talk.map((t, i) => t.role === 'user'
          ? <p key={i} ref={i >= talk.length - 2 ? asked : undefined} className="ml-auto w-fit max-w-[80%] px-3 py-2 rounded-[4px] bg-tint text-[15px] break-words">{t.text}</p>
          : <Said key={i}><BotAnswer reply={t.reply} loaded={s.moduleLoaded} program={s.currentId} load={load} /></Said>)}
        {busy && <Said thinking><p role="status" className="text-[15px] leading-6 text-muted">Looking that up…</p></Said>}
        {err && (
          <div role="alert" className="border-l-4 border-l-fail bg-fail-bg px-3 py-2 text-sm">
            <p className="font-semibold text-fail">CobolBot could not answer</p>
            <p className="mt-0.5 break-words">{err.message}</p>
            <button className="mt-1 text-accent underline" onClick={() => ask(err.question)}>Ask again</button>
          </div>
        )}
      </div>

      <div className="px-4 pt-3 pb-4 border-t border-line space-y-3">
        <div className="flex flex-wrap gap-2" role="group" aria-label="Suggested questions">
          {chips.map((q) => <button key={q} disabled={busy} onClick={() => ask(q)} className={pill}>{q}</button>)}
        </div>
        <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); ask(text) }}>
          <input ref={box} value={text} maxLength={MAX_QUESTION} onChange={(e) => setText(e.target.value)} aria-label="Your question about LegacyGuard" placeholder="Ask about LegacyGuard"
            className="flex-1 min-w-0 h-10 px-3 border border-rule rounded-[3px] bg-surface text-[15px]" />
          <button type="submit" disabled={busy || !text.trim()} className="h-10 px-5 rounded-[3px] bg-accent text-surface font-semibold hover:bg-ink disabled:opacity-40">Send</button>
        </form>
        <p className="text-xs text-muted">Typed questions go to {s.ai === 'Ollama' ? 'the local model' : 'Gemini'}. Do not paste code. Results are evidence within the tested inputs.</p>
      </div>
    </section>
  )
}

function Said({ children, thinking = false }: { children: React.ReactNode; thinking?: boolean }) {
  return <div className="flex items-start gap-3"><Mascot thinking={thinking} className="w-8 h-8 shrink-0" /><div className="min-w-0 flex-1 pt-1">{children}</div></div>
}

/** One answer with the screens it names. A screen that needs a program loads the chosen one on the way. */
export function BotAnswer({ reply, loaded, program, load }: { reply: BotReply; loaded: boolean; program: string; load: ((to: string) => void) | null }) {
  const pill = 'inline-block px-3 py-1 rounded-[3px] bg-ink text-page text-sm font-medium hover:bg-accent disabled:opacity-40'
  return (
    <>
      {reply.problem && <p className="mb-2 border-l-4 border-l-warn bg-warn-bg px-3 py-2 text-sm break-words"><b className="text-warn">Answered from saved facts.</b> {reply.problem}</p>}
      <Answer text={reply.answer} show={() => {}} />
      {reply.links.length > 0 && (
        <div className="mt-2.5 flex flex-wrap gap-2">
          {reply.links.map((l) => loaded || !needsProgram(l.to)
            ? <Link key={l.to} to={l.to} className={pill}>Open {l.label}</Link>
            : <button key={l.to} disabled={!load} onClick={() => load?.(l.to)} className={pill}>Load {program} and open {l.label}</button>)}
        </div>
      )}
      {reply.source === 'model' && <p className="mt-2 text-xs text-muted">Written by {reply.model} from LegacyGuard's own facts.</p>}
    </>
  )
}

/** A coding agent built from the things this site is about: a terminal visor for a face, a punch card for a body. */
export function Mascot({ thinking = false, className }: { thinking?: boolean; className?: string }) {
  return (
    <svg viewBox="0 0 48 48" aria-hidden="true" className={`bot ${thinking ? 'bot-thinking' : ''} ${className ?? ''}`}>
      <path d="M24 9V4.5" stroke="var(--color-ink)" strokeWidth="2" strokeLinecap="round" />
      <circle className="bot-lamp" cx="24" cy="4" r="2.5" fill="var(--color-accent)" />
      <path d="M4.5 17v6M43.5 17v6" stroke="var(--color-accent)" strokeWidth="3" strokeLinecap="round" />
      <rect x="7" y="9" width="34" height="22" rx="6" fill="var(--color-ink)" />
      <rect x="10.5" y="12.5" width="27" height="15" rx="3.5" fill="#0c1812" stroke="var(--color-map-hit)" strokeWidth="1" />
      <g className="bot-eyes" fill="#7fe0a3"><rect x="16" y="16" width="4" height="6" rx="1.5" /><rect x="28" y="16" width="4" height="6" rx="1.5" /></g>
      <path className="bot-mouth" d="M21.5 24.7h5" stroke="#7fe0a3" strokeWidth="1.5" strokeLinecap="round" />
      <g className="bot-dots" fill="#7fe0a3"><circle cx="17" cy="20" r="2" /><circle cx="24" cy="20" r="2" /><circle cx="31" cy="20" r="2" /></g>
      <path d="M14.5 33H35v12.5H11v-9z" fill="var(--color-card)" stroke="var(--color-card-edge)" strokeWidth="1" />
      <path d="m18.5 36.5-3 2.8 3 2.8M29.5 36.5l3 2.8-3 2.8M25.4 35.8l-2.8 7" fill="none" stroke="var(--color-ink)" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}
