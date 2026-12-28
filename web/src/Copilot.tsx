import { useEffect, useRef, useState, type ReactNode } from 'react'
import { useLocation, useNavigate } from 'react-router'
import { ApiError, api, type ChatReply } from './api'
import { useStore } from './store'
import { Button } from './ui'

type Turn = { role: 'user'; text: string } | { role: 'copilot'; text: string; reply?: ChatReply }

const ASK = {
  explain: 'Explain this COBOL module & its paragraphs',
  fail: 'Why did the parity test fail?',
  gaps: 'Which lines are still uncovered?',
  walk: 'Walk me through running a verification',
}
/** The usual questions, the ones that fit the screen first. */
export function promptsFor(screen: string): string[] {
  const first = { parity: ['fail'], trace: ['fail', 'gaps'], generate: ['gaps'], review: ['gaps'], report: ['gaps', 'fail'], analysis: ['explain'], home: ['walk'], portfolio: ['walk'], translate: ['walk'] }[screen] ?? []
  return [...new Set([...first, ...Object.keys(ASK)])].map((k) => ASK[k as keyof typeof ASK])
}
export const screenOf = (path: string) => path.split('/')[1] || 'home'

const PIECE = /(\*\*[^*\n]+\*\*|`[^`\n]+`|\[\s*(?:Lines?|L)\s*\d+[^\]\n]*\])/i
/** An answer in pieces: plain text, **bold**, `code` and [Lines 4-9, NAME]. */
export function pieces(text: string): { kind: 'text' | 'bold' | 'code' | 'cite'; text: string }[] {
  return text.split(PIECE).filter(Boolean).map((p) =>
    !PIECE.test(p) ? { kind: 'text', text: p } : p.startsWith('**') ? { kind: 'bold', text: p.slice(2, -2) } : p.startsWith('`') ? { kind: 'code', text: p.slice(1, -1) } : { kind: 'cite', text: p })
}

/** The Copilot: a button on every screen, and a panel beside the page that answers with lines you can click. */
export default function Copilot() {
  const s = useStore(), nav = useNavigate(), screen = screenOf(useLocation().pathname)
  const [open, setOpen] = useState(false)
  const [talks, setTalks] = useState<Record<string, Turn[]>>({})
  const [text, setText] = useState('')
  const [busy, setBusy] = useState<string | null>(null)
  const [err, setErr] = useState<{ id: string; question: string; message: string } | null>(null)
  const end = useRef<HTMLDivElement>(null), box = useRef<HTMLTextAreaElement>(null), button = useRef<HTMLButtonElement>(null)
  const id = s.currentId, talk = talks[id] ?? []
  const bug = new URLSearchParams(useLocation().search).get('t') === 'bug' || (screen !== 'trace' && s.parity?.translation === 'bug')

  useEffect(() => { if (open) box.current?.focus() }, [open])
  useEffect(() => { end.current?.scrollIntoView({ block: 'end' }) }, [talk.length, busy, err, open])
  const close = () => { setOpen(false); setTimeout(() => button.current?.focus()) }

  const ask = async (question: string) => {
    question = question.trim()
    if (!question || busy) return
    const add = (t: Turn) => setTalks((all) => ({ ...all, [id]: [...(all[id] ?? []), t] }))
    setText(''); setErr(null); setBusy(id); add({ role: 'user', text: question })
    try {
      const reply = await api.chat({ module: id, screen, question, translation: bug ? 'bug' : 'correct', history: talk.map(({ role, text }) => ({ role, text })) })
      add({ role: 'copilot', text: reply.answer, reply })
    } catch (e) {
      setErr({ id, question, message: e instanceof ApiError || e instanceof Error ? e.message : String(e) })
    } finally { setBusy(null) }
  }
  const show = (start: number, stop: number) => nav(`/trace?${new URLSearchParams({ ...(bug ? { t: 'bug' } : {}), l: start === stop ? `${start}` : `${start}-${stop}` })}`)

  if (!open) return (
    <button ref={button} onClick={() => setOpen(true)} aria-expanded={false}
      className="fixed z-20 bottom-5 right-6 h-12 px-5 rounded-full bg-accent text-surface font-semibold text-[15px] border-2 border-surface shadow-lg hover:bg-ink">Ask Copilot</button>
  )
  return (
    <aside aria-label="Copilot" onKeyDown={(e) => { if (e.key === 'Escape') close() }}
      className="copilot fixed z-20 inset-y-0 right-0 w-full max-w-md lg:static lg:w-96 lg:shrink-0 bg-surface border-l border-rule flex flex-col min-h-0">
      <header className="px-4 py-3 flex items-center gap-3 border-b border-rule">
        <h2 className="text-lg font-bold flex-1">Copilot <span className="font-mono text-sm font-normal text-muted">{id}</span></h2>
        {talk.length > 0 && <button className="text-sm text-accent underline" onClick={() => { setTalks((all) => ({ ...all, [id]: [] })); setErr(null) }}>Clear</button>}
        <button className="text-sm text-accent underline" onClick={close}>Close</button>
      </header>
      <div className="flex-1 overflow-auto px-4 py-4 space-y-4" aria-live="polite">
        {talk.length === 0 && <p className="text-[15px]">Ask about {id}, its tests or what to do next. Answers name the COBOL lines they come from. Click one to see it beside its translation.</p>}
        {talk.map((t, i) => t.role === 'user'
          ? <p key={i} className="ml-8 px-3 py-2 rounded-[4px] bg-tint text-[15px] whitespace-pre-wrap">{t.text}</p>
          : <Answer key={i} text={t.text} reply={t.reply} show={show} />)}
        {busy && <p className="text-muted text-[15px]" role="status">Reading {busy} and its test results…</p>}
        {err && err.id === id && (
          <div role="alert" className="border-l-4 border-l-warn bg-warn-bg px-3 py-2 text-sm">
            <p className="font-semibold text-warn">The AI model did not answer</p>
            <p className="mt-0.5 break-words">{err.message}</p>
            <button className="mt-1 text-accent underline" onClick={() => { setTalks((all) => ({ ...all, [id]: (all[id] ?? []).slice(0, -1) })); ask(err.question) }}>Ask again</button>
          </div>
        )}
        <div ref={end} />
      </div>
      <div className="px-4 py-3 border-t border-rule space-y-2.5">
        <div className="flex flex-wrap gap-1.5">{promptsFor(screen).map((q) => (
          <button key={q} disabled={!!busy} onClick={() => ask(q)} className="px-2.5 py-1 rounded-full border border-rule text-sm text-left hover:bg-page disabled:opacity-40">{q}</button>
        ))}</div>
        <form className="flex gap-2 items-end" onSubmit={(e) => { e.preventDefault(); ask(text) }}>
          <textarea ref={box} rows={2} maxLength={1000} value={text} aria-label="Your question" placeholder={`Ask about ${id}`} onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); ask(text) } }}
            className="flex-1 px-2.5 py-1.5 border border-rule rounded-[4px] bg-surface text-[15px] resize-none" />
          <Button disabled={!!busy || !text.trim()} onClick={() => ask(text)}>Ask</Button>
        </form>
        <p className="text-xs text-muted">Your question and this program's source go to {s.ai === 'Ollama' ? 'the local model' : 'Gemini'}. Do not ask about confidential code.</p>
      </div>
    </aside>
  )
}

/** One answer. A line range the parser does not confirm is struck through instead of clickable. */
export function Answer({ text, reply, show }: { text: string; reply?: ChatReply; show: (start: number, end: number) => void }) {
  const line = (l: string) => pieces(l).map((p, i): ReactNode => {
    if (p.kind === 'bold') return <b key={i}>{p.text}</b>
    if (p.kind === 'code') return <code key={i} className="font-mono text-[13px] bg-page px-1 break-words">{p.text}</code>
    const c = p.kind === 'cite' && reply?.citations.find((x) => x.text === p.text)
    if (!c) return p.text
    return c.ok
      ? <button key={i} onClick={() => show(c.start, c.end)} title={`Show ${c.paragraph ?? 'these lines'}`} className="font-mono text-[13px] text-accent underline text-left">{p.text.slice(1, -1)}</button>
      : <span key={i} title={`Not confirmed: ${c.problem}`} className="font-mono text-[13px] text-fail line-through">{p.text.slice(1, -1)}</span>
  })
  const bad = reply?.citations.filter((c) => !c.ok).length ?? 0
  return (
    <div className="text-[15px] leading-6 space-y-1">
      {reply?.source === 'facts' && <p className="text-sm border-l-4 border-l-warn bg-warn-bg px-3 py-2 mb-2"><b className="text-warn">No AI model answered, so this comes from the parser and the test runs.</b> {reply.problem}</p>}
      {text.split('\n').filter((l) => l.trim()).map((l, i) => /^\s*[-*] /.test(l)
        ? <p key={i} className="pl-4 -indent-3">{'• '}{line(l.replace(/^\s*[-*] /, ''))}</p>
        : <p key={i} className={/^\s{2}/.test(l) ? 'pl-4' : ''}>{line(l.trim())}</p>)}
      {reply?.source === 'model' && (
        <p className="text-xs text-muted pt-1">
          Written by {reply.model}. {bad ? `${bad} cited range${bad === 1 ? ' is' : 's are'} wrong and crossed out.` : reply.citations.length ? 'The parser confirms that every cited range exists.' : 'It cites no COBOL lines, so check it yourself.'}
        </p>
      )}
    </div>
  )
}
