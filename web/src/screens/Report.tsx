import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { api, moduleRef, type Report as ReportT, type ReportRow } from '../api'
import { useStore } from '../store'
import { Chip, Empty, ErrorPanel, Panel, SCOPE_LINE, SkeletonRows } from '../ui'
import { BUGS, LostResult, MutationResult } from './Parity'

const LABEL: Record<string, string> = { sample_data: 'Shipped sample data', baseline: 'One-shot Gemini baseline', legacyguard: 'LegacyGuard loop' }
const DEFAULT_ASSUMPTIONS = ['Batch programs only (no CICS or DB2)', 'ASCII sample data', 'TRAN-ORIG-TS and TRAN-PROC-TS masked', 'GnuCOBOL is not the mainframe runtime']
const fmt = (v: number | null | undefined, suffix = '') => (v == null ? '-' : `${v}${suffix}`)

export default function Report() {
  const s = useStore()
  const [rep, setRep] = useState<ReportT | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const load = () => { setErr(null); api.report().then((r) => { setRep(r); s.setReportReady(!!r.available && r.rows.length > 0) }).catch(setErr) }
  useEffect(load, [])

  const now = s.coverage?.tests ? s.coverage : null
  const ready = rep && rep.available !== false && rep.rows.length > 0
  return (
    <div className="px-10 py-8 space-y-5 max-w-6xl">
      <div className="flex items-center gap-4 flex-wrap">
        <h1 className="text-3xl font-bold flex-1">Evaluation & Run Report</h1>
        {s.accepted > 0 && <a className="text-sm font-semibold text-accent underline" href={api.testPackUrl()} download title="A zip with the accepted tests. It runs on a build server without this app.">Download the test pack</a>}
        <Link className="text-sm font-semibold text-accent underline" to="/trace">See coverage line by line</Link>
        <a className="text-sm font-semibold text-accent underline" href={api.reportPdfUrl()} download>Download {moduleRef.id} as PDF</a>
      </div>
      <p className="text-sm text-muted">{SCOPE_LINE}</p>
      <ErrorPanel error={err} onRetry={load} />
      {ready && <Verdict rep={rep} />}
      <Panel title={<>{ready ? 'Same module, three ways to get tests' : `Tests of ${moduleRef.id}`} {rep?.generated_at && <span className="font-mono text-xs text-muted ml-2">{rep.generated_at}, {rep.runs_per_source} run(s) per source</span>}</>}
        actions={ready ? <a className="text-sm text-accent underline" href={api.reportHtmlUrl()} target="_blank" rel="noreferrer">Export HTML</a> : undefined}>
        {!rep ? <SkeletonRows rows={3} cols={8} /> : !ready && !now ? (
          <Empty>No tests of {moduleRef.id} yet. <Link className="text-accent underline" to="/generate">Generate tests</Link> or <Link className="text-accent underline" to="/review">write one</Link>, and its figures appear here.</Empty>
        ) : (
          <table className="data">
            <thead><tr><th>Source</th><th>Line %</th><th>Arm %</th><th>Wrong expected outputs</th><th>Gemini calls</th><th>Tokens in / out</th><th>Seconds</th><th>Est. cost (USD)</th><th>Failed runs</th></tr></thead>
            <tbody>{now && (
              <tr>
                <td className="font-medium">Tests in the app now <span className="block text-xs font-normal text-muted">{now.tests} tests{now.by_hand ? `, ${now.by_hand} written by hand` : ''}</span></td>
                <td className="font-mono">{fmt(now.line_pct)}</td><td className="font-mono">{fmt(now.arm_pct)}</td>
                <td className="text-muted">none: GnuCOBOL decides</td><td className="text-muted" colSpan={5}>{ready ? 'The rows below were measured earlier with eval.py' : 'No eval.py measurement of this program'}</td>
              </tr>
            )}{rep.rows.map((r) => (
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

      {rep?.mutation && <Panel title="Mutation score of the correct translation"><MutationResult m={rep.mutation} /></Panel>}
      {rep?.cobol_mutation && <Panel title="Bugs planted in the COBOL"><MutationResult m={rep.cobol_mutation} /></Panel>}
      {rep?.lost_digits && <Panel title="Results too big for their field"><LostResult m={rep.lost_digits} /></Panel>}
      {ready && <Panel title="Coverage by source"><div className="p-3"><RaceChart rows={rep.rows} /></div></Panel>}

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

/** The evaluation in one sentence, from the numbers below it. */
function Verdict({ rep }: { rep: ReportT }) {
  const row = (src: string) => rep.rows.find((r) => r.source === src)
  const lg = row('legacyguard'), base = row('baseline'), sample = row('sample_data')
  const par = rep.runs.find((r) => r.source === 'legacyguard' && r.parity)?.parity
  if (!lg) return null
  const bug = BUGS[moduleRef.id]?.[0] ?? 'bug'
  return (
    <p className="text-lg leading-relaxed max-w-4xl border-l-4 border-accent pl-4">
      LegacyGuard took branch-arm coverage{sample ? <> from <b className="font-mono">{fmt(sample.arm_pct, '%')}</b> (shipped data)</> : ''} to{' '}
      <b className="font-mono">{fmt(lg.arm_pct, '%')}</b>, with every expected output produced by GnuCOBOL
      {par && <>, and its tests {par.bug_caught ? <b className="text-pass">caught the planted {bug}</b> : <b className="text-fail">missed the planted {bug}</b>}</>}.
      {base?.wrong_expected != null && <> The one-shot baseline reached <b className="font-mono">{fmt(base.arm_pct, '%')}</b>, but <b className="text-fail">{base.wrong_expected}% of the outputs it guessed were wrong</b>, so its tests cannot be used as they are.</>}
    </p>
  )
}

/** Horizontal bars, plain SVG: line % (solid) and arm % (outline) per source. */
function RaceChart({ rows }: { rows: ReportRow[] }) {
  const W = 760, labelW = 210, barW = W - labelW - 110, rowH = 54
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
            <text x={0} y={y + 18} fontSize="14" fill="var(--color-ink)" fontWeight={r.source === 'legacyguard' ? 700 : 400}>{LABEL[r.source]}</text>
            {r.source === 'baseline' && r.wrong_expected != null && <text x={0} y={y + 35} fontSize="12" fill="var(--color-fail)">{r.wrong_expected}% of its outputs wrong</text>}
            {r.source === 'legacyguard' && <text x={0} y={y + 35} fontSize="12" fill="var(--color-pass)">outputs from GnuCOBOL</text>}
            <rect x={labelW} y={y} width={lw} height={16} fill="var(--color-map-hit)" />
            <text x={labelW + lw + 6} y={y + 13} fontSize="12" fill="var(--color-ink)" fontFamily="ui-monospace, monospace">lines {fmt(r.line_pct, '%')}</text>
            <rect x={labelW} y={y + 20} width={aw} height={16} fill="none" stroke="var(--color-map-hit)" strokeWidth={1.5} />
            <text x={labelW + aw + 6} y={y + 33} fontSize="12" fill="var(--color-ink)" fontFamily="ui-monospace, monospace">arms {fmt(r.arm_pct, '%')}</text>
          </g>
        )
      })}
    </svg>
  )
}
