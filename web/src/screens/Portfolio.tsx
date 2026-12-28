import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router'
import { api, type PortfolioProgram } from '../api'
import { useStore } from '../store'
import { Chip, Empty, ErrorPanel, Panel, SkeletonRows, wholePct } from '../ui'

const TONE = { ready: 'pass', subroutine: 'warn', unsupported: 'warn', failed: 'fail' } as const
const pct = (v: number | null) => (v == null ? '-' : wholePct(v))

/** Every program at once: what runs here, how well it is tested, and what it depends on. */
export default function Portfolio() {
  const s = useStore()
  const nav = useNavigate()
  const [rows, setRows] = useState<PortfolioProgram[] | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const [filter, setFilter] = useState<string>('all')
  const [sel, setSel] = useState<string | null>(null)
  const load = () => { setErr(null); api.portfolio().then((r) => setRows(r.programs)).catch(setErr) }
  useEffect(load, [])
  const counts = useMemo(() => (rows ?? []).reduce<Record<string, number>>((c, r) => ({ ...c, [r.status]: (c[r.status] ?? 0) + 1 }), {}), [rows])
  const shown = (rows ?? []).filter((r) => filter === 'all' || r.status === filter)
  const open = (id: string) => { s.selectModule(id); nav('/') }

  return (
    <div className="px-4 lg:px-7 py-7 space-y-6 max-w-[1240px]">
      <header className="flex items-end gap-x-6 gap-y-3 flex-wrap">
        <div className="flex-1 basis-[28rem]">
          <h1 className="text-[2.4rem] leading-tight">Portfolio: every program at once</h1>
          <p className="text-base text-muted mt-1">Coverage, parity and calls across the AWS CardDemo programs.</p>
        </div>
        <div className="flex gap-2 flex-wrap" role="group" aria-label="Filter by status">
          {['all', 'ready', 'subroutine', 'unsupported', 'failed'].filter((k) => k === 'all' || counts[k]).map((k) => (
            <button key={k} onClick={() => setFilter(k)} aria-pressed={filter === k}
              className={`h-8 px-3 rounded-md border text-[13px] font-semibold ${filter === k ? 'bg-ink text-page border-ink' : 'bg-surface border-rule hover:bg-elevated'}`}>
              {k} {k === 'all' ? rows?.length ?? '' : counts[k]}
            </button>
          ))}
        </div>
      </header>
      <ErrorPanel error={err} onRetry={load} />
      {rows && <Cluster rows={rows} sel={sel} onSelect={setSel} />}
      <section aria-label="Programs" className="border border-rule rounded-lg overflow-hidden bg-surface">
        {!rows ? <SkeletonRows rows={8} cols={8} /> : shown.length === 0 ? <Empty>No programs with this status.</Empty> : (
          <div className="max-h-[32rem] overflow-auto">
            <table className="data">
              <thead className="sticky top-0"><tr><th>Program</th><th>Status</th><th className="num">Line %</th><th className="num">Arm %</th><th className="num">Tests</th><th className="num">Parity (correct)</th><th className="num">Planted bug</th><th className="num">Mutants caught</th><th className="num">Action</th></tr></thead>
              <tbody>{shown.map((r) => (
                <tr key={r.id} onClick={() => setSel(r.id === sel ? null : r.id)} className={`cursor-pointer ${r.id === sel ? 'bg-tint' : 'hover:bg-elevated'}`}>
                  <td className="font-mono font-semibold">{r.id}</td>
                  <td><Chip tone={TONE[r.status]}>{r.status}</Chip>{(r.status !== 'ready' || r.reason.includes('stand-in')) && <div className="text-xs text-muted mt-0.5 max-w-xs truncate" title={r.reason}>{r.reason.split('\n')[0]}</div>}</td>
                  <td className="font-mono num">{pct(r.line_pct)}</td><td className="font-mono num font-semibold text-pass">{pct(r.arm_pct)}</td>
                  <td className="font-mono num">{r.tests ? `${r.accepted}/${r.tests}` : '-'}</td>
                  <td className="font-mono num">{!r.parity ? <span className="text-muted">{r.translation ? 'no accepted tests' : '-'}</span>
                    : 'error' in r.parity ? <span className="text-fail" title={r.parity.error}>error</span>
                    : <span className={r.parity.passed === r.parity.run ? 'text-pass' : 'text-fail'}>{r.parity.passed}/{r.parity.run} match</span>}</td>
                  <td className="num">{r.parity && !('error' in r.parity) ? (r.parity.bug_caught ? <Chip tone="pass">caught</Chip> : <Chip tone="fail">missed</Chip>) : <span className="text-muted">-</span>}</td>
                  <td className="font-mono num">{r.mutation ? `${r.mutation.caught}/${r.mutation.mutants}` : '-'}</td>
                  <td className="num" onClick={(e) => e.stopPropagation()}>{r.status === 'ready' && <button className="font-semibold text-accent hover:underline whitespace-nowrap" aria-label={`Open ${r.id}`} onClick={() => open(r.id)}>Open <span aria-hidden="true">→</span></button>}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        )}
      </section>
      <p className="text-sm text-muted">Coverage is from each program's latest finished generation. Parity runs now, on its accepted tests. Select a row to see its calls.</p>
      {rows && <Dependencies rows={rows} sel={sel} onSelect={setSel} />}
    </div>
  )
}

type Link = { from: string; to: string; kind: 'call' | 'transfer' }

/** Every CALL and program-to-program transfer, each once. The abend service every batch program calls is left out. */
export function links(rows: PortfolioProgram[]): Link[] {
  const svc = (t: string) => (t.startsWith('MQ') ? 'MQ series' : t === 'CBLTDLI' ? 'IMS (CBLTDLI)' : t)
  const seen = new Set<string>()
  return rows.flatMap((r) => [
    ...r.calls.filter((t) => t !== 'CEE3ABD').map((t) => ({ from: r.id, to: svc(t), kind: 'call' as const })),
    ...r.transfers.map((t) => ({ from: r.id, to: t, kind: 'transfer' as const })),
  ]).filter((e) => { const k = `${e.from}>${e.to}>${e.kind}`; return !seen.has(k) && !!seen.add(k) })
}

const MOST = 8

/** The programs the small graph shows: the selected one with those it is linked to, else the most linked ones. */
export function cluster(edges: Link[], sel: string | null): { nodes: string[]; more: number } {
  const count: Record<string, number> = {}
  for (const e of edges) for (const n of [e.from, e.to]) count[n] = (count[n] ?? 0) + 1
  const ranked = Object.keys(count).sort((a, b) => count[b] - count[a] || a.localeCompare(b))
  const near = sel ? ranked.filter((n) => n !== sel && edges.some((e) => (e.from === sel && e.to === n) || (e.to === sel && e.from === n))) : ranked
  const nodes = near.slice(0, sel ? MOST - 1 : MOST)
  return { nodes: (sel ? [sel, ...nodes] : nodes).sort(), more: sel ? near.length - nodes.length : 0 }
}

function Cluster({ rows, sel, onSelect }: { rows: PortfolioProgram[]; sel: string | null; onSelect: (id: string | null) => void }) {
  const all = links(rows)
  const { nodes, more } = cluster(all, sel)
  const alone = sel && nodes.length === 1
  const step = 1140 / nodes.length, Y = 176
  const x = (n: string) => step * (nodes.indexOf(n) + 0.5)
  const own = new Set(rows.map((r) => r.id)), drawn = new Set<string>()
  const edges = all.filter((e) => nodes.includes(e.from) && nodes.includes(e.to) && (!sel || e.from === sel || e.to === sel))
    .filter((e) => { const k = [e.from, e.to].sort().join() + e.kind; return !drawn.has(k) && !!drawn.add(k) })
  return (
    <section aria-label="Who calls whom" className="border border-rule rounded-lg bg-surface px-5 py-4">
      <div className="flex items-baseline gap-x-6 gap-y-1 flex-wrap">
        <h2 className="text-lg font-semibold">Who calls whom</h2>
        <p className="text-[13px] text-muted flex-1">{sel ? <>{alone ? `${sel} has no calls to or from another program, apart from the abend service.` : `${sel} and the programs linked to it.`}{more > 0 && ` ${more} more in the full list below.`} <button className="text-accent font-semibold underline" onClick={() => onSelect(null)}>Show the most linked</button></> : `The ${nodes.length} with the most links. Select one to see its own.`}</p>
        <p className="text-xs font-semibold text-muted"><span className="inline-block w-6 border-t-2 border-accent-dark align-middle mr-1.5" />CALL<span className="inline-block w-6 border-t-2 border-dashed border-muted align-middle ml-5 mr-1.5" />CICS XCTL</p>
      </div>
      <div className="overflow-x-auto"><svg viewBox="0 0 1140 215" className="w-full min-w-[820px] h-auto block mt-1" role="group" aria-label="Call and transfer graph of these programs">
        <path d={`M20 ${Y}H1120`} stroke="var(--color-line)" />
        {edges.map((e) => {
          const [a, b] = [x(e.from), x(e.to)].sort((p, q) => p - q), h = 40 + ((b - a) / 1140) * 210
          return <path key={e.from + e.to + e.kind} d={`M${a} ${Y - 16}C${a + (b - a) * 0.2} ${Y - 16 - h} ${b - (b - a) * 0.2} ${Y - 16 - h} ${b} ${Y - 16}`} fill="none" strokeWidth="1.8"
            stroke={e.kind === 'call' ? 'var(--color-accent-dark)' : 'var(--color-muted)'} strokeDasharray={e.kind === 'call' ? undefined : '6 4'} opacity={e.kind === 'call' ? 1 : 0.65} />
        })}
        {nodes.map((n) => {
          const inside = own.has(n), on = n === sel, pick = () => onSelect(on ? null : n)
          return (
            <g key={n} transform={`translate(${x(n) - 54} ${Y - 16})`} className={inside ? 'cursor-pointer' : ''}
              {...(inside ? { role: 'button', tabIndex: 0, 'aria-pressed': on, onClick: pick, onKeyDown: (k: React.KeyboardEvent) => { if (k.key === 'Enter' || k.key === ' ') { k.preventDefault(); pick() } } } : {})}>
              <rect width="108" height="32" rx="5" fill={on ? 'var(--color-accent)' : inside ? 'var(--color-elevated)' : 'var(--color-surface)'} stroke={on ? 'var(--color-accent-dark)' : 'var(--color-rule)'} strokeWidth="1.3" />
              <text x="54" y="20.5" textAnchor="middle" fontSize="12.5" fontWeight="600" fontFamily="var(--font-mono)" fill={on ? 'var(--color-surface)' : inside ? 'var(--color-ink)' : 'var(--color-muted)'}>{n}</text>
            </g>
          )
        })}
      </svg></div>
    </section>
  )
}

/** CALLs and program-to-program transfers as a vertical arc diagram, then the copybooks programs share. */
function Dependencies({ rows, sel, onSelect }: { rows: PortfolioProgram[]; sel: string | null; onSelect: (id: string | null) => void }) {
  const edges = links(rows)
  const order = Object.fromEntries(rows.map((r, i) => [r.id, i]))
  const nodes = [...new Set(edges.flatMap((e) => [e.from, e.to]))].sort((a, b) => (order[a] ?? 999) - (order[b] ?? 999) || a.localeCompare(b))
  const y = Object.fromEntries(nodes.map((n, i) => [n, 14 + i * 22]))
  const X = 150, H = nodes.length * 22 + 10
  const on = (e: { from: string; to: string }) => !sel || e.from === sel || e.to === sel
  const copies = Object.entries(rows.reduce<Record<string, string[]>>((m, r) => { r.copies.forEach((c) => (m[c] ??= []).push(r.id)); return m }, {}))
    .filter(([, ps]) => ps.length > 1).sort((a, b) => b[1].length - a[1].length || a[0].localeCompare(b[0]))
  return (
    <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
      <Panel title="Every call and transfer">
        <div className="p-3">
          <p className="text-sm text-muted mb-2">
            <span className="inline-block w-6 border-t-2 border-accent align-middle mr-1" />CALL
            <span className="inline-block w-6 border-t-2 border-dashed border-muted align-middle ml-4 mr-1" />hands control to another program (CICS XCTL).
            Grey names are services outside CardDemo. Left out: CEE3ABD, the abend service every batch program calls.
          </p>
          <div className="max-h-[44rem] overflow-y-auto"><svg width={520} height={H} viewBox={`0 0 520 ${H}`} role="img" aria-label="Call and transfer graph">
            {edges.map((e, i) => {
              const y1 = y[e.from], y2 = y[e.to], r = Math.abs(y2 - y1) / 2
              return <path key={i} d={`M ${X} ${y1} A ${Math.min(r, 380)} ${r} 0 0 ${y2 > y1 ? 1 : 0} ${X} ${y2}`} fill="none"
                stroke={e.kind === 'call' ? 'var(--color-accent)' : 'var(--color-muted)'} strokeDasharray={e.kind === 'call' ? undefined : '4 3'}
                strokeWidth={sel && on(e) ? 2.5 : 1.5} opacity={on(e) ? 1 : 0.12} />
            })}
            {nodes.map((n) => {
              const inside = n in order, active = !sel || n === sel || edges.some((e) => on(e) && (e.from === n || e.to === n))
              return (
                <g key={n} onClick={() => inside && onSelect(n === sel ? null : n)} className={inside ? 'cursor-pointer' : ''} opacity={active ? 1 : 0.3}>
                  <circle cx={X} cy={y[n]} r={4} fill={inside ? 'var(--color-ink)' : 'var(--color-muted)'} />
                  <text x={X - 10} y={y[n] + 4} textAnchor="end" fontSize="13" fontFamily="ui-monospace, monospace"
                    fill={inside ? 'var(--color-ink)' : 'var(--color-muted)'} fontWeight={n === sel ? 700 : 400}>{n}</text>
                </g>
              )
            })}
          </svg></div>
        </div>
      </Panel>
      <Panel title={`Copybooks shared by more than one program (${copies.length})`}>
        <div className="max-h-[40rem] overflow-y-auto">
          <table className="data">
            <thead className="sticky top-0 bg-surface"><tr><th>Copybook</th><th>Used by</th></tr></thead>
            <tbody>{copies.map(([c, ps]) => (
              <tr key={c} className={sel && ps.includes(sel) ? 'bg-tint' : ''}>
                <td className="font-mono font-semibold whitespace-nowrap">{c} <span className="text-muted font-normal">{ps.length}</span></td>
                <td className="font-mono text-[13px]">{ps.map((p, i) => <span key={p}>{i ? ', ' : ''}<span className={p === sel ? 'font-bold underline' : ''}>{p}</span></span>)}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      </Panel>
    </div>
  )
}
