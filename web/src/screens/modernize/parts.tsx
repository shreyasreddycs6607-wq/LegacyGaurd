import { useMe } from '../../SignIn'
import { useCallback, useEffect, useState, type ReactNode } from 'react'
import { Chip } from '../../ui'
import type { Diff, Metrics } from './client'

type Tone = 'pass' | 'fail' | 'warn' | 'neutral' | 'accent'
const TONES: Record<string, Tone> = {
  completed: 'pass', passed: 'pass', approved: 'pass', accepted: 'pass',
  failed: 'fail', blocked: 'fail', rejected: 'fail', compilation_error: 'fail', runtime_error: 'fail', timed_out: 'fail', unsupported: 'fail',
  requires_review: 'warn', waiting: 'warn', stale: 'warn', pending: 'warn', needs_clarification: 'warn', proposed: 'warn', inconclusive: 'warn', changes_requested: 'warn', interrupted: 'warn', cancelled: 'warn',
  running: 'accent',
}
const WORDS: Record<string, string> = {
  passed: 'Matches', failed: 'Failed', requires_review: 'Needs an engineer', waiting: 'Waits for an engineer', stale: 'Out of date', compilation_error: 'Does not compile', runtime_error: 'Stopped with an error',
  timed_out: 'Out of time', inconclusive: 'Not decided', needs_clarification: 'Question open', changes_requested: 'Changes requested', blocked: 'Could not run',
}
export const words = (s: string) => WORDS[s] ?? s.charAt(0).toUpperCase() + s.slice(1).replace(/_/g, ' ')

/** A status in words, with its colour. `quiet` is for a pending step that waits for nobody. */
export function Status({ of, quiet, text }: { of: string; quiet?: boolean; text?: string }) {
  return <Chip tone={quiet ? 'neutral' : TONES[of] ?? 'neutral'}>{text ?? words(of)}</Chip>
}

/** Says that a result was made from something that changed since. */
export function Stale({ what, changed }: { what: string; changed: string[] }) {
  return changed.length ? <p role="status" className="border border-warn-border bg-warn-bg text-warn rounded-md px-4 py-2.5 text-sm font-medium">{what} out of date: {changed.join(' and ')} changed since.</p> : null
}

/** A share as a count first, and a percentage only when there is something to divide by. Never rounded up to 100%. */
export const share = (n: number, of: number, pct: number | null) => (pct == null ? 'nothing to compare yet' : `${n} of ${of} (${pct < 100 ? Math.min(pct, 99.9) : 100}%)`)

export function Figures({ m }: { m: Metrics }) {
  const left = [[m.failed, 'differ'], [m.execution_errors, 'stopped with an error'], [m.blocked + m.unsupported, 'could not run'], [m.inconclusive, 'not decided']] as const
  const cells: [string, string, string][] = [
    ['Tests that match', share(m.passed, m.comparable, m.parity_pct), m.all_match ? 'text-pass' : m.passed < m.total ? 'text-fail' : ''],
    ['Tests that ran on both', share(m.executed, m.total, m.execution_pct), ''],
    ['Business rules a test reaches', share(m.rules_tested, m.rules, m.rule_pct), m.untested_rules.length ? 'text-warn' : ''],
    ['Not matching', left.filter(([n]) => n).map(([n, t]) => `${n} ${t}`).join(', ') || 'none', m.all_match ? '' : 'text-fail'],
  ]
  return (
    <dl className="grid sm:grid-cols-2 xl:grid-cols-4">
      {cells.map(([k, v, c]) => <div key={k} className="px-4 py-3 border-b xl:border-b-0 xl:border-r last:border-0 border-line"><dt className="text-sm text-muted">{k}</dt><dd className={`text-lg font-semibold tnum ${c}`}>{v}</dd></div>)}
    </dl>
  )
}

export const diffPlace = (d: Diff) => [d.where, d.line != null && `line ${d.line}`, d.field].filter(Boolean).join(', ')

/** Spaces at the end of a line as dots: they count in an exact comparison and nobody can see them. */
export const dots = (l: string) => l.replace(/ +$/, (m) => '·'.repeat(m.length))

/** Text of both programs with the lines that differ marked. */
export function Beside({ left, right, exact = true }: { left: string; right: string; exact?: boolean }) {
  const a = left.split('\n'), b = right.split('\n')
  const same = (i: number) => (exact ? a[i] === b[i] : a[i]?.trimEnd() === b[i]?.trimEnd())
  const col = (title: string, lines: string[], tone: string) => (
    <div className="min-w-0"><h4 className="text-sm font-semibold px-3 py-1.5 bg-elevated border-b border-line">{title}</h4>
      <pre tabIndex={0} aria-label={title} className="font-mono text-[13px] leading-5 py-2 overflow-auto max-h-80">{lines.map((l, i) => <div key={i} className={`px-3 ${same(i) ? '' : tone}`}>{(same(i) ? l : dots(l)) || ' '}</div>)}</pre></div>
  )
  return <div className="grid lg:grid-cols-2 divide-y lg:divide-y-0 lg:divide-x divide-line border border-line rounded-md overflow-hidden">{col('Original (GnuCOBOL)', a, 'bg-pass-bg')}{col('Converted code (Python)', b, 'bg-fail-bg text-fail')}</div>
}

/** Code with line numbers; `mark` are line numbers to show in colour, `show` is the one to scroll to. */
export function Code({ text, mark, label, tone = 'bg-warn-bg', show }: { text: string; mark?: (n: number) => boolean; label: string; tone?: string; show?: number }) {
  const box = (el: HTMLPreElement | null) => { if (el && show && !el.dataset.shown) { el.dataset.shown = '1'; el.scrollTop = Math.max(0, (show - 4) * 20); el.scrollIntoView({ block: 'nearest' }) } }
  return <pre ref={box} tabIndex={0} aria-label={label} className="font-mono text-[13px] leading-5 overflow-auto max-h-[40rem] py-2">{text.replace(/\n$/, '').split('\n').map((l, i) => (
    <div key={i} className={`flex ${mark?.(i + 1) ? tone : ''}`}><span className="w-12 shrink-0 pr-3 text-right text-muted select-none">{i + 1}</span><span className="whitespace-pre pr-3">{l}</span></div>))}</pre>
}

/** A unified difference, coloured by its first character. */
export function DiffText({ text }: { text: string }) {
  if (!text) return <p className="px-4 py-3 text-sm text-muted">The two versions are the same.</p>
  const tone = (l: string) => (/^(---|\+\+\+|@@)/.test(l) ? 'text-muted' : l[0] === '+' ? 'bg-pass-bg text-pass' : l[0] === '-' ? 'bg-fail-bg text-fail' : '')
  return <pre tabIndex={0} aria-label="Changes" className="font-mono text-[13px] leading-5 overflow-auto max-h-[32rem] py-2">{text.split('\n').map((l, i) => <div key={i} className={`px-4 ${tone(l)}`}>{l || ' '}</div>)}</pre>
}

// ---------- Markdown, as far as our own documents use it ----------
function inline(t: string): ReactNode[] {
  return t.replace(/\\\|/g, '|').split(/(\*\*.+?\*\*)/).map((p, i) => (p.startsWith('**') && p.length > 4 ? <b key={i}>{p.slice(2, -2)}</b> : p))
}
const cells = (row: string) => row.replace(/^\||\|$/g, '').split(/(?<!\\)\|/).map((c) => c.trim())

export function Markdown({ text }: { text: string }) {
  const out: ReactNode[] = [], lines = text.split('\n')
  for (let i = 0; i < lines.length; i++) {
    const l = lines[i], h = l.match(/^(#{1,3}) (.*)/)
    if (h) out.push(h[1].length === 1 ? <h2 key={i} className="text-2xl font-semibold">{h[2]}</h2> : <h3 key={i} className="text-lg font-semibold pt-2">{h[2]}</h3>)
    else if (l.startsWith('```')) {
      const from = i + 1
      while (++i < lines.length && !lines[i].startsWith('```'));
      if (l === '```mermaid') out.push(<p key={`n${from}`} className="text-sm text-muted">The diagram as Mermaid text. GitHub and other Markdown viewers draw it.</p>)
      out.push(<pre key={from} tabIndex={0} className="font-mono text-[13px] leading-5 bg-elevated rounded-md p-3 overflow-auto">{lines.slice(from, i).join('\n')}</pre>)
    } else if (l.startsWith('|')) {
      const from = i
      while (lines[i + 1]?.startsWith('|')) i++
      out.push(<div key={from} className="overflow-x-auto border border-line rounded-md"><table className="data"><thead><tr>{cells(l).map((c, k) => <th key={k}>{c}</th>)}</tr></thead>
        <tbody>{lines.slice(from + 2, i + 1).map((r, j) => <tr key={j}>{cells(r).map((c, k) => <td key={k}>{inline(c)}</td>)}</tr>)}</tbody></table></div>)
    } else if (l.startsWith('- ')) {
      const from = i
      while (lines[i + 1]?.startsWith('- ')) i++
      out.push(<ul key={from} className="list-disc pl-5 space-y-1">{lines.slice(from, i + 1).map((x, k) => <li key={k}>{inline(x.slice(2))}</li>)}</ul>)
    } else if (l.trim()) out.push(<p key={i}>{inline(l)}</p>)
  }
  return <div className="space-y-3 max-w-5xl">{out}</div>
}

// ---------- loading and acting ----------
/** Loads when `key` changes; keeps what is shown while it loads again. */
export function useLoad<T>(load: () => Promise<T>, key: unknown) {
  const [data, setData] = useState<T | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const [n, setN] = useState(0)
  useEffect(() => {
    let stop = false
    load().then((d) => { if (!stop) { setData(d); setErr(null) } }).catch((e) => { if (!stop) setErr(e) })
    return () => { stop = true }
  }, [key, n]) // eslint-disable-line react-hooks/exhaustive-deps
  return { data, setData, err, reload: useCallback(() => setN((x) => x + 1), []) }
}

/** One action at a time: which one runs, and what went wrong with the last. */
export function useAct(done: () => void) {
  const [busy, setBusy] = useState<string | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const act = async (name: string, go: () => Promise<unknown>) => {
    setBusy(name); setErr(null)
    try { await go(); done(); return true } catch (e) { setErr(e); return false } finally { setBusy(null) }
  }
  return { busy, err, act }
}

const WHO = 'lg-engineer'
export const savedName = () => { try { return localStorage.getItem(WHO) ?? '' } catch { return '' } }
export const saveName = (v: string) => { try { localStorage.setItem(WHO, v) } catch { /* private window */ } }
export const day = (iso: string) => new Date(iso).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
export const FIELD = 'h-9 px-2 rounded-md border border-rule bg-surface text-sm'
export const AREA = 'w-full rounded-md border border-rule bg-surface p-2 text-sm'

/** Who decides: the signed-in reviewer, or a name to type on a server without sign-in. */
export function Reviewer({ who, setWho, bare = false }: { who: string; setWho: (v: string) => void; bare?: boolean }) {
  const { id } = useMe()
  if (id) return bare ? <b>{id}</b> : <p className="text-sm"><span className="block text-muted mb-1">Decisions are signed by</span><b className="h-9 flex items-center">{id}</b></p>
  const field = <input aria-label="Your name" className={`${FIELD} w-64 max-w-full`} value={who} placeholder="Name of the engineer" onChange={(e) => { setWho(e.target.value); saveName(e.target.value) }} />
  return bare ? field : <label className="text-sm"><span className="block text-muted mb-1">Your name, for decisions and the history</span>{field}</label>
}
