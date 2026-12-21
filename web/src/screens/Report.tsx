import { useEffect, useState } from 'react'
import { api, type Report as ReportT, type ReportRow } from '../api'
import { useStore } from '../store'
import { Chip, Empty, ErrorPanel, Panel, SCOPE_LINE, SkeletonRows } from '../ui'

const LABEL: Record<string, string> = { sample_data: 'Shipped sample data', baseline: 'One-shot Gemini baseline', legacyguard: 'LegacyGuard loop' }
const DEFAULT_ASSUMPTIONS = ['Batch programs only (no CICS or DB2)', 'ASCII sample data', 'TRAN-ORIG-TS and TRAN-PROC-TS masked', 'GnuCOBOL is not the mainframe runtime']
const fmt = (v: number | null | undefined, suffix = '') => (v == null ? '-' : `${v}${suffix}`)

export default function Report() {
  const s = useStore()
  const [rep, setRep] = useState<ReportT | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const load = () => { setErr(null); api.report().then((r) => { setRep(r); s.setReportReady(!!r.available && r.rows.length > 0) }).catch(setErr) }
  useEffect(load, [])

  const ready = rep && rep.available !== false && rep.rows.length > 0
  return (
    <div className="px-10 py-8 space-y-5 max-w-6xl">
      <h1 className="text-3xl font-bold">Evaluation & Run Report</h1>
      <p className="text-sm text-muted">{SCOPE_LINE}</p>
      <ErrorPanel error={err} onRetry={load} />
      <Panel title={<>Evaluation: same module, three sources {rep?.generated_at && <span className="font-mono text-xs text-muted ml-2">{rep.generated_at}, {rep.runs_per_source} run(s) per source</span>}</>}
        actions={ready ? <a className="text-sm text-accent underline" href={api.reportHtmlUrl()} target="_blank" rel="noreferrer">Export HTML</a> : undefined}>
        {!rep ? <SkeletonRows rows={3} cols={8} /> : !ready ? (
          <Empty>No baseline evaluation file found (<span className="font-mono">eval/results.json</span>). Run <span className="font-mono">python eval.py</span> or inspect live server runs below.</Empty>
        ) : (
          <table className="data">
            <thead><tr><th>Source</th><th>Line %</th><th>Arm %</th><th>Wrong expected outputs</th><th>Gemini calls</th><th>Tokens in / out</th><th>Seconds</th><th>Est. cost (USD)</th><th>Failed runs</th></tr></thead>
            <tbody>{rep.rows.map((r) => (
              <tr key={r.source} className={r.source === 'legacyguard' ? 'bg-tint' : ''}>
                <td className="font-medium">{LABEL[r.source]}</td>
                <td className="font-mono">{fmt(r.line_pct)}</td><td className="font-mono">{fmt(r.arm_pct)}</td>
                <td className="font-mono">{r.source === 'baseline' ? <span className={r.wrong_expected ? 'text-fail font-semibold' : ''}>{fmt(r.wrong_expected, '% of guessed fields')}</span> : <span className="text-muted">none: GnuCOBOL decides</span>}</td>
                <td className="font-mono">{r.gemini_calls}</td><td className="font-mono">{r.tokens_in} / {r.tokens_out}</td>
                <td className="font-mono">{fmt(r.seconds)}</td><td className="font-mono">{r.cost_usd.toFixed(4)}</td>
                <td className={`font-mono ${r.failed_runs ? 'text-fail' : ''}`}>{r.failed_runs ?? 0}</td>
              </tr>
            ))}</tbody>
          </table>
        )}
      </Panel>

      {ready && <Panel title="Coverage race"><div className="p-3"><RaceChart rows={rep.rows} /></div></Panel>}

      {ready && (
        <Panel title="Every run, failures included">
          <table className="data">
            <thead><tr><th>Source</th><th>Run</th><th>Status</th><th>Line %</th><th>Arm %</th><th>Rounds / stop</th><th>Planted bug caught</th><th>Error</th></tr></thead>
            <tbody>{rep.runs.map((r, i) => (
              <tr key={i}>
                <td>{LABEL[r.source] ?? r.source}</td><td className="font-mono">{r.run ?? r.run_id ?? i + 1}</td>
                <td>{r.ok ? <Chip tone="pass">ok</Chip> : <Chip tone="fail">failed</Chip>}</td>
                <td className="font-mono">{fmt(r.line_pct)}</td><td className="font-mono">{fmt(r.arm_pct)}</td>
                <td className="font-mono">{r.rounds ? `${r.rounds} / ${r.stop_reason}` : '-'}</td>
                <td>{r.parity ? (r.parity.bug_caught ? <Chip tone="pass">caught ({r.parity.tests} tests)</Chip> : <Chip tone="fail">missed</Chip>) : '-'}</td>
                <td className="font-mono text-fail">{r.error}</td>
              </tr>
            ))}</tbody>
          </table>
        </Panel>
      )}

      {!!rep?.jobs?.length && (
        <Panel title="Test generation jobs on this server">
          <table className="data">
            <thead><tr><th>Job</th><th>Status</th><th>Stop reason</th><th>Line %</th><th>Arm %</th><th>Gemini calls</th><th>Tokens in / out</th><th>Seconds</th><th>Started (UTC)</th></tr></thead>
            <tbody>{rep.jobs.map((j) => (
              <tr key={j.job_id}>
                <td className="font-mono">{j.job_id}</td>
                <td>{j.status === 'done' ? <Chip tone="pass">done</Chip> : j.status === 'failed' ? <Chip tone="fail">failed</Chip> : <Chip tone="neutral">{j.status}</Chip>}</td>
                <td>{j.stop_reason ?? '-'}</td><td className="font-mono">{fmt(j.line_pct)}</td><td className="font-mono">{fmt(j.arm_pct)}</td>
                <td className="font-mono">{j.gemini_calls}</td><td className="font-mono">{j.tokens_in} / {j.tokens_out}</td>
                <td className="font-mono">{fmt(j.seconds)}</td><td className="font-mono">{j.created_at}</td>
              </tr>
            ))}</tbody>
          </table>
        </Panel>
      )}

      {!!rep?.run_log?.length && (
        <Panel title={`Test runs on this server (${rep.run_log.length})`}>
          <table className="data">
            <thead><tr><th>Run</th><th>Test</th><th>Source</th><th>Return code</th><th>ms</th><th>When (UTC)</th><th>Error</th></tr></thead>
            <tbody>{rep.run_log.map((r) => (
              <tr key={r.run_id}>
                <td className="font-mono">{r.run_id}</td><td className="font-mono">{r.test_id ?? '-'}</td><td>{r.source}</td>
                <td>{r.rc === 0 ? <Chip tone="pass">0</Chip> : <Chip tone="fail">{r.rc ?? '-'}</Chip>}</td>
                <td className="font-mono">{r.duration_ms ?? '-'}</td><td className="font-mono">{r.created_at}</td>
                <td className="font-mono text-fail">{r.error}</td>
              </tr>
            ))}</tbody>
          </table>
        </Panel>
      )}

      <Panel title="Assumptions and limitations">
        <ul className="list-disc pl-8 py-3 pr-3 text-sm space-y-1">
          {(rep?.assumptions?.length ? rep.assumptions : DEFAULT_ASSUMPTIONS).map((a) => <li key={a}>{a}</li>)}
          <li>Parity results are evidence within the tested inputs. Inputs outside them were not checked.</li>
          <li>The pass rate on unmodified code is 100% by construction. Coverage and caught bugs are the real measures.</li>
        </ul>
      </Panel>
    </div>
  )
}

/** Horizontal bars, plain SVG: line % (solid) and arm % (outline) per source. */
function RaceChart({ rows }: { rows: ReportRow[] }) {
  const W = 760, labelW = 210, barW = W - labelW - 60, rowH = 54
  const ticks = [0, 25, 50, 75, 100]
  return (
    <svg width="100%" viewBox={`0 0 ${W} ${rows.length * rowH + 30}`} role="img" aria-label="Coverage by source">
      {ticks.map((t) => (
        <g key={t}>
          <line x1={labelW + (barW * t) / 100} x2={labelW + (barW * t) / 100} y1={0} y2={rows.length * rowH} stroke="var(--color-rule)" />
          <text x={labelW + (barW * t) / 100} y={rows.length * rowH + 16} fontSize="12" textAnchor="middle" fill="var(--color-muted)" fontFamily="ui-monospace, monospace">{t}%</text>
        </g>
      ))}
      {rows.map((r, i) => {
        const y = i * rowH + 8
        const lw = (barW * (r.line_pct ?? 0)) / 100, aw = (barW * (r.arm_pct ?? 0)) / 100
        return (
          <g key={r.source}>
            <text x={0} y={y + 22} fontSize="14" fill="var(--color-ink)" fontWeight={r.source === 'legacyguard' ? 700 : 400}>{LABEL[r.source]}</text>
            <rect x={labelW} y={y} width={lw} height={16} fill="#16a34a" />
            <text x={labelW + lw + 6} y={y + 13} fontSize="12" fill="var(--color-ink)" fontFamily="ui-monospace, monospace">lines {fmt(r.line_pct, '%')}</text>
            <rect x={labelW} y={y + 20} width={aw} height={16} fill="none" stroke="#16a34a" strokeWidth={1.5} />
            <text x={labelW + aw + 6} y={y + 33} fontSize="12" fill="var(--color-ink)" fontFamily="ui-monospace, monospace">arms {fmt(r.arm_pct, '%')}</text>
          </g>
        )
      })}
    </svg>
  )
}
