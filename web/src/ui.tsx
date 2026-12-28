import type { ReactNode } from 'react'
import { ApiError, type ErrorCode, type TestCase } from './api'

type Variant = 'primary' | 'secondary' | 'danger' | 'pass'

/** The look of a button, for a link that acts like one. */
export function buttonClass(variant: Variant = 'primary') {
  const v = {
    primary: 'bg-accent text-surface border-accent hover:bg-accent-dark hover:border-accent-dark',
    secondary: 'bg-surface text-ink border-rule hover:bg-elevated',
    danger: 'bg-fail-bg text-fail border-fail-border hover:bg-fail/20',
    pass: 'bg-pass-bg text-pass border-pass-border hover:bg-pass/20',
  }[variant]
  return `h-9 px-4 rounded-md border text-sm font-semibold inline-flex items-center justify-center gap-1.5 whitespace-nowrap disabled:opacity-40 disabled:cursor-not-allowed ${v}`
}

export function Button({ children, onClick, disabled, variant = 'primary', title }: {
  children: ReactNode; onClick?: () => void; disabled?: boolean; variant?: Variant; title?: string
}) {
  return <button title={title} disabled={disabled} onClick={onClick} className={buttonClass(variant)}>{children}</button>
}

/** Colour means status: pass (green), fail (red), warn (amber), neutral. */
export function Chip({ tone, children, title }: { tone: 'pass' | 'fail' | 'warn' | 'neutral' | 'accent'; children: ReactNode; title?: string }) {
  const t = {
    pass: 'border-pass-border text-pass bg-pass-bg',
    fail: 'border-fail-border text-fail bg-fail-bg',
    warn: 'border-warn-border text-warn bg-warn-bg',
    neutral: 'border-line text-muted bg-surface',
    accent: 'border-tint-border text-accent bg-tint',
  }[tone]
  return <span title={title} className={`inline-block px-2 py-0.5 border rounded text-xs font-medium whitespace-nowrap ${t}`}>{children}</span>
}

export function Panel({ title, actions, children, className = '' }: { title?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`bg-surface border border-rule rounded-lg overflow-hidden ${className}`}>
      {(title || actions) && (
        <header className="flex items-center gap-3 px-4 py-2.5 border-b border-line">
          <h2 className="text-lg font-semibold flex-1">{title}</h2>{actions}
        </header>
      )}
      <div className="overflow-x-auto">{children}</div>
    </section>
  )
}

export function SkeletonRows({ rows = 6, cols = 4 }: { rows?: number; cols?: number }) {
  return (
    <table className="data"><tbody>
      {Array.from({ length: rows }, (_, i) => (
        <tr key={i}>{Array.from({ length: cols }, (_, j) => <td key={j}><div className="skeleton" style={{ width: `${40 + ((i * 7 + j * 13) % 50)}%` }} /></td>)}</tr>
      ))}
    </tbody></table>
  )
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="px-6 py-10 text-center text-muted text-sm max-w-prose mx-auto">{children}</div>
}

const ERROR_TITLE: Record<ErrorCode, string> = {
  invalid_input: 'The request was rejected as invalid input',
  compile_error: 'GnuCOBOL could not compile the program',
  gemini_unavailable: 'The AI model did not answer',
  replay_miss: 'Replay mode has no saved reply for this request',
  not_found: 'Not found',
  network: 'The LegacyGuard API is not reachable',
  unauthorized: 'You are not signed in',
  forbidden: 'Your role does not allow this',
  too_large: 'The upload is too large',
  too_many_requests: 'Too many requests',
  quota: 'The workspace is full',
  worker_required: 'This server does not run uploaded programs',
  accounts_off: 'Private workspaces are off',
}
const ERROR_HINT: Partial<Record<ErrorCode, string>> = {
  gemini_unavailable: 'The message below says why. Try again later; everything that does not need the model still works.',
  replay_miss: 'The server is set to saved replies only (LG_REPLAY=1). Turn that off to call the model live.',
  not_found: 'It may have been removed, or the program is not loaded yet.',
  compile_error: 'The compiler message below names the file and line.',
}

export function ErrorPanel({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  if (!error) return null
  const code: ErrorCode = error instanceof ApiError ? error.code : 'network'
  const msg = error instanceof Error ? error.message : String(error)
  return (
    <div className="border border-fail-border border-l-4 border-l-fail rounded-md bg-fail-bg px-4 py-3 text-sm" role="alert">
      <div className="flex items-start gap-3">
        <div className="flex-1">
          <div className="font-semibold text-fail">{ERROR_TITLE[code]} <span className="font-mono text-xs">[{code}]</span></div>
          {ERROR_HINT[code] && <div className="text-ink mt-0.5">{ERROR_HINT[code]}</div>}
          <pre className="font-mono text-[13px] whitespace-pre-wrap mt-1 text-ink">{msg}</pre>
        </div>
        {onRetry && <Button variant="secondary" onClick={onRetry}>Retry</Button>}
      </div>
    </div>
  )
}

export function Meter({ label, pct, tone = 'pass' }: { label: string; pct: number; tone?: 'pass' | 'accent' }) {
  return (
    <div>
      <div className="flex justify-between items-baseline mb-1.5"><span className="text-sm text-muted">{label}</span><span className="font-mono text-2xl font-semibold tnum">{pct.toFixed(1)}%</span></div>
      <div className="h-2.5 bg-line rounded-[2px] overflow-hidden">
        <div className={`h-full transition-[width] duration-700 ease-out ${tone === 'pass' ? 'bg-pass' : 'bg-accent'}`} style={{ width: `${Math.min(pct, 100)}%` }} />
      </div>
    </div>
  )
}

export const armLines = (a: { start: number | null; end: number | null }) =>
  a.start == null ? 'no statements' : a.start === a.end ? `L${a.start}` : `L${a.start}-${a.end}`

/** Risk for one paragraph: Low when the paragraph and every arm of the branches on its lines are verified. */
export function paragraphRisk(p: { start: number; end: number; verified: boolean }, branches: { line: number; arms: { verified: boolean }[] }[]) {
  const unverified = branches.filter((b) => b.line >= p.start && b.line <= p.end).flatMap((b) => b.arms).filter((x) => !x.verified).length
  return { level: p.verified && unverified === 0 ? 'Low' : 'Review', unverified } as const
}

/** The brief's scope line, shown on Home and Report. */
export const SCOPE_LINE = 'Generated tests are proposals. Expected outputs come from GnuCOBOL runs, not from an AI model. It says nothing about inputs that were not tested.'

type Span = { start: number | null; end: number | null }

/** Line numbers a rationale cites ("line 233", "lines 230-235", "L233"), each checked against the parser:
 *  inside the targeted arm or on its branch line, only reached by the run, or contradicted. */
/** Arms and lines that no other test (rejected ones aside) reaches: what the suite loses without this one. */
export function onlyHere(t: TestCase, tests: TestCase[]) {
  const others = tests.filter((x) => x.id !== t.id && x.decision !== 'rejected' && x.run)
  const alone = <T,>(of: (x: TestCase) => T[]) => { const seen = new Set(others.flatMap(of)); return of(t).filter((v) => !seen.has(v)) }
  return { arms: alone((x) => x.run?.arms_hit ?? []), lines: alone((x) => x.run?.lines_hit ?? []) }
}

export function lineClaims(text: string, arm: Span | undefined, branchLine: number | undefined, hit: number[] = []) {
  const cited = new Set<number>()
  for (const m of text.matchAll(/\b(?:lines?|L)\s*(\d+)(?:\s*(?:-|to|through)\s*(\d+))?/gi)) {
    const a = +m[1], b = m[2] ? +m[2] : a
    for (let n = a; n <= Math.min(b, a + 50); n++) cited.add(n)
  }
  return [...cited].sort((x, y) => x - y).map((line) => {
    const inArm = arm?.start != null && line >= arm.start && line <= (arm.end ?? arm.start)
    const status: 'target' | 'reached' | 'contradicted' = inArm || line === branchLine ? 'target' : hit.includes(line) ? 'reached' : 'contradicted'
    return { line, status }
  })
}

/** Paragraphs that contain at least one line the run hit, in source order. */
export const paragraphsRun = (paras: { name: string; start: number; end: number }[], hit: number[] = []) =>
  paras.filter((p) => hit.some((l) => l >= p.start && l <= p.end)).map((p) => p.name)

/** A percentage without decimals, rounded down so 99.7 never reads as 100%. */
export const wholePct = (v: number) => `${Math.floor(v)}%`
