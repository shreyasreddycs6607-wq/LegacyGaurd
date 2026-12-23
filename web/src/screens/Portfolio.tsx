import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router'
import { api, type PortfolioProgram } from '../api'
import { useStore } from '../store'
import { Button, Chip, Empty, ErrorPanel, Panel, SkeletonRows, wholePct } from '../ui'

const TONE = { ready: 'pass', subroutine: 'neutral', unsupported: 'warn', failed: 'fail' } as const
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
    <div className="px-10 py-8 space-y-5 max-w-7xl">
      <div className="flex items-center gap-4 flex-wrap">
        <h1 className="text-3xl font-bold flex-1">Portfolio: every program at once</h1>
        <a className="text-sm font-semibold text-accent underline" href={api.portfolioPdfUrl()} download>Download as PDF</a>
      </div>
      <p className="text-muted max-w-3xl">Coverage is from each program's latest finished generation. Parity runs now, on its accepted tests. Select a row to see its links in the graph below.</p>
      <ErrorPanel error={err} onRetry={load} />
      <div className="flex gap-2 flex-wrap" role="group" aria-label="Filter by status">
        {['all', 'ready', 'subroutine', 'unsupported', 'failed'].filter((k) => k === 'all' || counts[k]).map((k) => (
          <button key={k} onClick={() => setFilter(k)} aria-pressed={filter === k}
            className={`h-9 px-3 rounded-[4px] border text-sm font-medium ${filter === k ? 'bg-ink text-page border-ink' : 'bg-surface border-rule hover:bg-page'}`}>
            {k} <span className="font-mono">{k === 'all' ? rows?.length ?? '' : counts[k]}</span>
          </button>
        ))}
      </div>
      <Panel title="Programs">
        {!rows ? <SkeletonRows rows={8} cols={8} /> : shown.length === 0 ? <Empty>No programs with this status.</Empty> : (
          <div className="max-h-[32rem] overflow-y-auto">
            <table className="data">
              <thead className="sticky top-0 bg-surface"><tr><th>Program</th><th>Status</th><th>Line %</th><th>Arm %</th><th>Tests</th><th>Parity (correct)</th><th>Planted bug</th><th>Mutants caught</th><th></th></tr></thead>
              <tbody>{shown.map((r) => (
                <tr key={r.id} onClick={() => setSel(r.id === sel ? null : r.id)} className={`cursor-pointer ${r.id === sel ? 'bg-tint' : 'hover:bg-page'}`}>
                  <td className="font-mono font-semibold">{r.id}</td>
                  <td><Chip tone={TONE[r.status]}>{r.status}</Chip>{(r.status !== 'ready' || r.reason.includes('stand-in')) && <div className="text-xs text-muted mt-0.5 max-w-xs truncate" title={r.reason}>{r.reason.split('\n')[0]}</div>}</td>
                  <td className="font-mono">{pct(r.line_pct)}</td><td className="font-mono">{pct(r.arm_pct)}</td>
                  <td className="font-mono">{r.tests ? `${r.accepted}/${r.tests}` : '-'}</td>
                  <td className="font-mono">{!r.parity ? <span className="text-muted">{r.translation ? 'no accepted tests' : '-'}</span>
                    : 'error' in r.parity ? <span className="text-fail" title={r.parity.error}>error</span>
                    : <span className={r.parity.passed === r.parity.run ? 'text-pass' : 'text-fail'}>{r.parity.passed}/{r.parity.run} match</span>}</td>
                  <td>{r.parity && !('error' in r.parity) ? (r.parity.bug_caught ? <Chip tone="pass">caught</Chip> : <Chip tone="fail">missed</Chip>) : <span className="text-muted">-</span>}</td>
                  <td className="font-mono">{r.mutation ? `${r.mutation.caught}/${r.mutation.mutants}` : '-'}</td>
                  <td onClick={(e) => e.stopPropagation()}>{r.status === 'ready' && <Button variant="secondary" onClick={() => open(r.id)}>Open</Button>}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        )}
      </Panel>
      {rows && <Dependencies rows={rows} sel={sel} onSelect={setSel} />}
    </div>
  )
}

/** CALLs and program-to-program transfers as a vertical arc diagram, then the copybooks programs share. */
function Dependencies({ rows, sel, onSelect }: { rows: PortfolioProgram[]; sel: string | null; onSelect: (id: string | null) => void }) {
  const svc = (t: string) => (t.startsWith('MQ') ? 'MQ series' : t === 'CBLTDLI' ? 'IMS (CBLTDLI)' : t)
  const seen = new Set<string>()
  const edges = rows.flatMap((r) => [
    ...r.calls.filter((t) => t !== 'CEE3ABD').map((t) => ({ from: r.id, to: svc(t), kind: 'call' as const })),
    ...r.transfers.map((t) => ({ from: r.id, to: t, kind: 'transfer' as const })),
  ]).filter((e) => { const k = `${e.from}>${e.to}>${e.kind}`; return !seen.has(k) && !!seen.add(k) })
  const order = Object.fromEntries(rows.map((r, i) => [r.id, i]))
  const nodes = [...new Set(edges.flatMap((e) => [e.from, e.to]))].sort((a, b) => (order[a] ?? 999) - (order[b] ?? 999) || a.localeCompare(b))
  const y = Object.fromEntries(nodes.map((n, i) => [n, 14 + i * 22]))
  const X = 150, H = nodes.length * 22 + 10
  const on = (e: { from: string; to: string }) => !sel || e.from === sel || e.to === sel
  const copies = Object.entries(rows.reduce<Record<string, string[]>>((m, r) => { r.copies.forEach((c) => (m[c] ??= []).push(r.id)); return m }, {}))
    .filter(([, ps]) => ps.length > 1).sort((a, b) => b[1].length - a[1].length || a[0].localeCompare(b[0]))
  return (
    <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
      <Panel title="Who calls whom">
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
