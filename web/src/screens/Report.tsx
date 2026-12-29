import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { api, moduleRef, type Report as ReportT, type ReportRow } from '../api'
import { useStore } from '../store'
import { Chip, Empty, ErrorPanel, Panel, SCOPE_LINE, SkeletonRows, buttonClass } from '../ui'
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
    <div className="px-4 lg:px-7 py-7 space-y-6 max-w-[1240px]">
      <header className="flex items-end gap-x-6 gap-y-3 flex-wrap">
        <div className="flex-1 basis-[28rem]">
          <h1 className="text-[2.4rem] leading-tight">Evaluation & Run Report</h1>
          <p className="text-base text-muted mt-1">{ready ? `Same module (${moduleRef.id}), three ways to get tests, all measured on GnuCOBOL.` : `The tests of ${moduleRef.id}, measured on GnuCOBOL.`}</p>
        </div>
        <div className="flex flex-wrap gap-2.5">
          <Link className={buttonClass('secondary')} to="/trace">See coverage line by line</Link>
          {s.accepted > 0 && <a className={buttonClass('secondary')} href={api.testPackUrl()} download title="A zip with the accepted tests. It runs on a build server without this app.">Download tests</a>}
          {ready && <a className={buttonClass('secondary')} href={api.reportHtmlUrl()} target="_blank" rel="noreferrer">Export HTML</a>}
          <a className={buttonClass()} href={api.reportPdfUrl()} download title={`Download the report of ${moduleRef.id}`}>Download PDF</a>
        </div>
      </header>
      <ErrorPanel error={err} onRetry={load} />
      {rep && ready && <Figures rep={rep} />}
      {rep && ready && <Panel title="Coverage by source" actions={<span className="font-mono text-[13px] text-muted">{moduleRef.id} · branch arms</span>}><Bars rows={rep.rows} /></Panel>}
      <Panel title={<>{ready ? 'The three compared' : `Tests of ${moduleRef.id}`} {rep?.generated_at && <span className="font-mono text-xs font-normal text-muted ml-2">{rep.generated_at}, {rep.runs_per_source} run(s) per source</span>}</>}>
        {!rep ? <SkeletonRows rows={3} cols={8} /> : !ready && !now ? (
          <Empty>No tests of {moduleRef.id} yet. <Link className="text-accent underline" to="/generate">Generate tests</Link> or <Link className="text-accent underline" to="/review">write one</Link>, and its figures appear here.</Empty>
        ) : (
          <div className="overflow-x-auto"><table className="data">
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
          </table></div>
        )}
      </Panel>
      <p className="border-l-[3px] border-accent bg-elevated rounded-md px-4 py-2.5 text-sm text-muted">{SCOPE_LINE}</p>

      {rep?.mutation && <Panel title="Mutation score of the correct translation"><MutationResult m={rep.mutation} /></Panel>}
      {rep?.cobol_mutation && <Panel title="Bugs planted in the COBOL"><MutationResult m={rep.cobol_mutation} /></Panel>}
      {rep?.lost_digits && <Panel title="Results too big for their field"><LostResult m={rep.lost_digits} /></Panel>}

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

/** The evaluation in three figures, each from the rows and runs below it. */
export function Figures({ rep }: { rep: ReportT }) {
  const row = (src: string) => rep.rows.find((r) => r.source === src)
  const lg = row('legacyguard'), base = row('baseline'), sample = row('sample_data')
  if (!lg) return null
  const par = rep.runs.find((r) => r.source === 'legacyguard' && r.parity)?.parity
  const m = rep.mutation, bug = BUGS[moduleRef.id]?.[0] ?? 'bug'
  const gain = lg.arm_pct != null && sample?.arm_pct != null ? lg.arm_pct - sample.arm_pct : null
  return (
    <div className="grid gap-4 md:grid-cols-3">
      {lg.arm_pct != null
        ? <Figure name="Branch arm coverage" bar="bg-accent" value={`${lg.arm_pct}%`} side={gain != null && gain > 0 ? `+${gain.toFixed(1)} pts` : ''} tone="text-pass">{sample?.arm_pct != null ? `Up from ${sample.arm_pct}% with the shipped sample data` : 'Reached by the generated tests'}</Figure>
        : <Figure name="Line coverage" bar="bg-accent" value={fmt(lg.line_pct, '%')} side="" tone="text-pass">This program has no branches</Figure>}
      <Figure name="Expected outputs guessed by AI" bar="bg-pass" value="None" good side={base?.wrong_expected != null ? `vs ${base.wrong_expected}% wrong` : ''} tone="text-fail">{base?.wrong_expected != null ? 'GnuCOBOL decides each one. The one-shot baseline guessed them' : 'GnuCOBOL decides each one'}</Figure>
      {m
        ? <Figure name="Planted bugs caught" bar="bg-warn-border" value={`${m.caught}/${m.mutants}`} side={par ? (par.bug_caught ? 'demo bug caught' : 'demo bug missed') : ''} tone={par?.bug_caught ? 'text-pass' : 'text-fail'}>Small changes made to the correct translation, one at a time</Figure>
        : <Figure name="Planted bug" bar="bg-warn-border" value={par ? (par.bug_caught ? 'Caught' : 'Missed') : '-'} side="" tone="text-pass">{par ? `The ${bug} in the translation, over ${par.tests} tests` : 'Not measured for this program'}</Figure>}
    </div>
  )
}

function Figure({ name, bar, value, side, tone, good, children }: { name: string; bar: string; value: string; side: string; tone: string; good?: boolean; children: React.ReactNode }) {
  return (
    <section className="border border-rule rounded-lg overflow-hidden bg-surface">
      <div className={`h-1 ${bar}`} />
      <div className="px-5 pt-4 pb-4">
        <h2 className="text-[11px] font-semibold tracking-[0.08em] uppercase text-muted">{name}</h2>
        <p className="mt-2 flex items-baseline gap-2.5 flex-wrap font-mono"><span className={`text-[2.2rem] leading-10 font-bold ${good ? 'text-pass' : ''}`}>{value}</span>{side && <span className={`text-[13px] font-semibold ${tone}`}>{side}</span>}</p>
        <p className="mt-1.5 text-[13px] text-muted">{children}</p>
      </div>
    </section>
  )
}

const BAR = { legacyguard: 'bg-accent', baseline: 'bg-fail', sample_data: 'bg-map-other' }

/** One bar per source, best first: how many branch arms its inputs reach. Lines when the program has no branches. */
export function Bars({ rows }: { rows: ReportRow[] }) {
  const pct = (r: ReportRow) => r.arm_pct ?? r.line_pct ?? 0
  return (
    <div className="px-5 py-4 space-y-4">
      {[...rows].reverse().map((r) => {
        const main = r.source === 'legacyguard'
        return (
          <div key={r.source}>
            <p className="flex justify-between gap-4 text-sm mb-1.5">
              <span className={main ? 'font-semibold' : 'text-muted'}>{LABEL[r.source]}{r.source === 'baseline' && r.wrong_expected != null && ` (${r.wrong_expected}% of its guessed outputs wrong)`}</span>
              <span className="font-mono text-[13px]"><span className="text-muted mr-4">lines {fmt(r.line_pct, '%')}</span><b className={r.source === 'baseline' ? 'text-fail' : ''}>{r.arm_pct == null ? 'no branches' : `${r.arm_pct}%`}</b></span>
            </p>
            <div className="h-5 bg-elevated border border-line"><div className={`h-full ${BAR[r.source]}`} style={{ width: `${Math.min(100, pct(r))}%` }} /></div>
          </div>
        )
      })}
    </div>
  )
}
