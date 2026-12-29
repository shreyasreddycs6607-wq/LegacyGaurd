import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router'
import { api, moduleRef, type Range, type Trace as TraceT } from '../api'
import { BUGS } from './Parity'
import CodeView from '../CodeView'
import { Button, Chip, Empty, ErrorPanel, SkeletonRows } from '../ui'
import { useStore } from '../store'

const touches = (a: Range, b: Range) => a[0] <= b[1] && b[0] <= a[1]
const size = (r: Range) => r[1] - r[0]
export const span = (r: Range) => (r[0] === r[1] ? `L${r[0]}` : `L${r[0]}-${r[1]}`)
/** "464-465" or "464", as in the address of the page. */
export const parseSpan = (s: string | null): Range | null => {
  const m = s?.match(/^(\d+)(?:-(\d+))?$/)
  return m ? [+m[1], Math.max(+m[1], +(m[2] ?? m[1]))] : null
}

type Mapping = NonNullable<TraceT['translation']>['mappings'][number]
/** The narrowest piece of the translation about these COBOL lines, or (side = python) these lines of the translation. */
export function nearest(maps: Mapping[], at: Range, side: 'cobol_lines' | 'python_lines' = 'cobol_lines'): Mapping | null {
  return maps.filter((m) => touches(m[side], at)).sort((a, b) => size(a[side]) - size(b[side]) || size(a.python_lines) - size(b.python_lines))[0] ?? null
}

/** Every test on these lines, the ones that found a wrong value there first. */
export function testsAt(t: TraceT, at: Range) {
  const wrong = new Set(t.failing.filter((f) => [f.cobol_lines, ...f.steps.map((s) => s.cobol_lines)].some((r) => r && touches(r, at))).map((f) => f.test_id))
  return t.tests.filter((x) => x.lines_hit.some((n) => n >= at[0] && n <= at[1]))
    .map((x) => ({ ...x, wrong: wrong.has(x.id) })).sort((a, b) => +b.wrong - +a.wrong || a.id.localeCompare(b.id))
}

/** COBOL and its translation side by side. Click either one to see its counterpart, and which tests ran those lines. */
export default function Trace() {
  const s = useStore()
  const [q, setQ] = useSearchParams()
  const bug = q.get('t') === 'bug', lang = q.get('lang') ?? 'python'
  const [t, setT] = useState<TraceT | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const load = () => { setErr(null); api.trace(bug ? 'bug' : 'correct', lang).then(setT).catch(setErr) }
  useEffect(load, [bug, lang, s.accepted, s.coverage?.tests]) // eslint-disable-line react-hooks/exhaustive-deps

  const go = (next: Record<string, string | null>) => setQ((old) => {
    const p = new URLSearchParams(old)
    for (const [k, v] of Object.entries(next)) v == null ? p.delete(k) : p.set(k, v)
    return p
  }, { replace: true })
  const pick = (r: Range) => go({ l: r[0] === r[1] ? `${r[0]}` : `${r[0]}-${r[1]}`, test: null, file: null, field: null })

  const maps = t?.translation?.mappings ?? []
  const diff = t?.failing.find((f) => f.test_id === q.get('test') && f.file === q.get('file') && f.field === q.get('field')) ?? null
  const at = diff?.cobol_lines ?? parseSpan(q.get('l'))
  const map = at ? nearest(maps, at) : null
  const code = diff?.python_lines ?? map?.python_lines ?? null
  const para = at && t?.paragraphs.find((p) => p.start <= at[0] && at[0] <= p.end)
  const hits = at && t ? testsAt(t, at) : []
  const near = at && t ? t.failing.filter((f) => [f.cobol_lines, ...f.steps.map((x) => x.cobol_lines)].some((r) => r && touches(r, at))) : []
  const nonce = q.toString()
  const focus = useMemo(() => (at ? { start: at[0], end: at[1] } : null), [nonce, !!t]) // eslint-disable-line react-hooks/exhaustive-deps
  const codeFocus = useMemo(() => (code ? { start: code[0], end: code[1] } : null), [nonce, t]) // eslint-disable-line react-hooks/exhaustive-deps
  const lines = useMemo(() => {
    const of = (k: string) => Object.entries(t?.line_status ?? {}).filter(([, v]) => v === k).map(([n]) => +n)
    const partial = of('partial')
    return { hit: [...of('covered'), ...partial], executable: Object.keys(t?.line_status ?? {}).map(Number), partial,
      wrong: [...new Set((t?.failing ?? []).flatMap((f) => (f.cobol_lines ? Array.from({ length: size(f.cobol_lines) + 1 }, (_, i) => f.cobol_lines![0] + i) : [])))] }
  }, [t])

  if (err) return <div className="p-8"><ErrorPanel error={err} onRetry={load} /></div>
  if (!t) return <div className="p-8"><SkeletonRows rows={8} cols={3} /></div>
  const status = at && at[0] === at[1] ? t.line_status[at[0]] : null
  const dead = at && t.dead.find((d) => touches([d.start, d.end], at) && size(at) <= d.end - d.start + 1)
  const tr = t.translation
  return (
    <div className="flex flex-col xl:h-full min-h-0">
      <header className="px-5 py-3 flex items-center gap-x-4 gap-y-2 flex-wrap border-b border-rule bg-surface">
        <h1 className="text-2xl">Line by line</h1>
        <select aria-label="Paragraph" value={para?.name && at ? `${para.start}` : ''} onChange={(e) => { const p = t.paragraphs.find((x) => `${x.start}` === e.target.value); if (p) pick([p.start, p.end]) }}
          className="h-9 px-2 border border-rule rounded-md bg-surface font-mono text-sm max-w-xs">
          <option value="" disabled>Go to a paragraph</option>
          {t.paragraphs.map((p) => <option key={p.start} value={p.start}>{`${p.start}-${p.end}  ${p.name}`}</option>)}
        </select>
        {tr && (
          <div className="flex border border-rule rounded-md overflow-hidden" role="group" aria-label="Translation">
            {(BUGS[moduleRef.id] ? [false, true] : [false]).map((b) => (
              <button key={String(b)} aria-pressed={bug === b} onClick={() => go({ t: b ? 'bug' : null, test: null, file: null, field: null })}
                className={`px-3 h-9 text-sm ${bug === b ? 'bg-accent text-page' : 'bg-surface hover:bg-elevated'}`}>{b ? 'With planted bug' : 'Correct translation'}</button>
            ))}
          </div>
        )}
        {t.parity && <Chip tone={t.parity.tests_passed === t.parity.tests_run ? 'pass' : 'fail'}>{t.parity.tests_passed} of {t.parity.tests_run} accepted tests match</Chip>}
        <span className="flex gap-4 text-sm text-muted ml-auto">
          <Key c="#2c9455">ran</Key><Key c="#c98a12">ran, one way only</Key><Key c="#d8574b">never ran</Key>
        </span>
      </header>

      <div className={`grid flex-1 min-h-0 ${tr ? 'xl:grid-cols-2' : ''}`}>
        <section aria-label="COBOL source" className="flex flex-col min-h-0 h-96 xl:h-auto border-b xl:border-b-0 xl:border-r border-rule bg-surface">
          <p className="px-4 py-1.5 text-sm border-b border-line"><b>COBOL</b> <span className="font-mono text-muted">{t.program_id}.cbl</span></p>
          <div className="flex-1 min-h-0"><CodeView size={12} source={t.source} {...lines} focus={focus} onPick={(n) => pick([n, n])} /></div>
        </section>
        {tr && (
          <section aria-label="Translation" className="flex flex-col min-h-0 h-96 xl:h-auto bg-surface">
            <p className="px-4 py-1.5 text-sm border-b border-line"><b>{lang === 'python' ? 'Python' : lang}</b> <span className="font-mono text-muted">{tr.file}</span></p>
            <div className="flex-1 min-h-0"><CodeView size={12} source={tr.source} focus={codeFocus} onPick={(n) => { const m = nearest(maps, [n, n], 'python_lines'); if (m) pick(m.cobol_lines) }} /></div>
          </section>
        )}
      </div>

      <section aria-label="Selected lines" className="xl:h-64 shrink-0 overflow-auto border-t border-rule bg-surface px-5 py-3 text-sm">
        {!at ? (
          t.failing.length ? (
            <>
              <p className="font-semibold text-[15px]">{t.failing.length} wrong value{t.failing.length === 1 ? '' : 's'}. Pick one to see the lines it comes from.</p>
              <Failing list={t.failing} go={go} />
            </>
          ) : <Empty>{t.coverage.tests ? 'Click a line on either side. You then see its counterpart and the tests that ran it.' : 'Click a line on either side to see its counterpart. Colours appear once tests have run: use Generate tests, or write one on Review.'}</Empty>
        ) : (
          <div className="grid lg:grid-cols-2 gap-x-8 gap-y-4">
            <div>
              <h2 className="text-lg font-bold"><span className="font-mono text-[15px]">{span(at)}</span> {para?.name ?? 'outside the paragraphs'}</h2>
              <p className="mt-0.5 text-muted">
                {tr && (code ? <>Translated in <span className="font-mono text-ink">{tr.file.split('/').pop()}</span> lines <span className="font-mono text-ink">{code[0]}-{code[1]}</span>. </> : lang === 'python' ? 'The translation has no counterpart of these lines. ' : 'Only the Python translation is mapped line by line. ')}
                {status === 'partial' && 'Tests ran this decision, but never with one of its outcomes.'}{status === 'uncovered' && !dead && 'No test has run this line.'}{dead && `No input can reach this. ${dead.why}`}
              </p>
              {diff && <p className="mt-2 text-[15px]">In <b className="font-mono">{diff.test_id}</b>, COBOL gave <b className="font-mono text-pass">{diff.expected}</b> and the translation gave <b className="font-mono text-fail">{diff.actual}</b> for <span className="font-mono">{diff.field}</span>.</p>}
              {(diff ?? near[0])?.hint && <p className="mt-1.5"><b>Likely cause of the wrong value:</b> {(diff ?? near[0]).hint}</p>}
              {diff && diff.steps.length > 0 && (
                <>
                  <h3 className="font-semibold mt-3">COBOL statements behind this value</h3>
                  <ol className="mt-1 space-y-1">{diff.steps.map((x) => (
                    <li key={x.cobol_lines[0]} className={`font-mono text-[13px] pl-2 border-l-4 ${touches(x.cobol_lines, diff.cobol_lines!) ? 'border-l-fail' : 'border-l-line'}`}>
                      <span className="text-muted">{span(x.cobol_lines)}</span> {x.code}</li>
                  ))}</ol>
                  <p className="mt-2 text-muted">Found by reading the program backwards from this field, through statements this test ran. The marked one is where to look first.</p>
                </>
              )}
              {diff && !diff.cobol_lines && <p className="mt-2 text-muted">No COBOL statement could be tied to this difference.</p>}
            </div>
            <div>
              <h3 className="font-semibold text-[15px]">{hits.length ? `${hits.length} test${hits.length === 1 ? '' : 's'} ran ${at[0] === at[1] ? 'this line' : 'these lines'}` : t.coverage.tests ? `No test ran ${at[0] === at[1] ? 'this line' : 'these lines'}` : 'No tests yet'}</h3>
              <div className="flex flex-wrap gap-1.5 mt-1.5">{hits.map((x) => (
                <Chip key={x.id} tone={x.wrong ? 'fail' : x.decision === 'accepted' ? 'pass' : 'neutral'}
                  title={`${x.wrong ? 'Found a wrong value here. ' : ''}${x.decision}${x.by_hand ? ', written by hand' : ''}${x.target_arm ? `, aimed at ${x.target_arm}` : ''}`}>{x.id}</Chip>
              ))}</div>
              {hits.length > 0 && <p className="text-muted mt-1.5">Green: accepted. {hits.some((x) => x.wrong) && 'Red: found a wrong value that comes from here. '}Plain: not decided yet.</p>}
              {near.length > 0 && !diff && <Failing list={near} go={go} />}
              <div className="mt-3"><Button variant="secondary" onClick={() => go({ l: null, test: null, file: null, field: null })}>Clear selection</Button></div>
            </div>
          </div>
        )}
        <p className="mt-3 text-muted">{t.note}</p>
      </section>
    </div>
  )
}

function Failing({ list, go }: { list: TraceT['failing']; go: (n: Record<string, string | null>) => void }) {
  return (
    <ul className="mt-2 space-y-1">{list.slice(0, 40).map((f) => (
      <li key={f.test_id + f.file + f.field}>
        <button className="text-left font-mono text-[13px] text-accent underline" onClick={() => go({ l: null, test: f.test_id, file: f.file, field: f.field })}>
          {f.test_id} {f.file} {f.field}
        </button>
        <span className="font-mono text-[13px]"> COBOL {String(f.expected).slice(0, 60)}, translation <span className="text-fail">{String(f.actual).slice(0, 60)}</span>{f.cobol_lines && `, ${span(f.cobol_lines)}`}</span>
      </li>
    ))}{list.length > 40 && <li className="text-muted">and {list.length - 40} more</li>}</ul>
  )
}

const Key = ({ c, children }: { c: string; children: React.ReactNode }) => (
  <span className="inline-flex items-center gap-1.5"><span className="w-3 h-3 rounded-[2px]" style={{ background: c }} />{children}</span>
)
