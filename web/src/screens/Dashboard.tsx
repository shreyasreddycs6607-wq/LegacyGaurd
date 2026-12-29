import { Link, useNavigate } from 'react-router'
import { useStore } from '../store'
import { Button, Empty, ErrorPanel, Panel, SkeletonRows, buttonClass } from '../ui'
import { listProjects, type ProjectRow } from './modernize/client'
import { useLoad } from './modernize/parts'
import { ProjectTable, UploadButton, useStart } from './modernize/start'
import { HELP, STAGES, verdict } from './modernize/stages'

/** The counts on the Dashboard. A project without a comparison counts as neither verified nor failed. */
export function overview(rows: ProjectRow[]) {
  const failed = rows.map((r) => (r.metrics ? r.metrics.failed + r.metrics.execution_errors : 0))
  return { projects: rows.length, verified: rows.filter((r) => verdict(r).tone === 'pass').length, waiting: rows.filter((r) => r.status === 'waiting' && !r.moved).length, failed: failed.reduce((a, b) => a + b, 0), failedIn: failed.filter(Boolean).length }
}

const TOUR = [['banking/LOANELIG', 'Banking', 'Who may get a loan'], ['payroll/OVERTIME', 'Payroll', 'Pay for extra hours'], ['insurance/PREMIUM', 'Insurance', 'The price of a policy']] as const

/** Where to begin, what waits for a person, and what went wrong. It asks for the project list only. */
export default function Dashboard() {
  const { modules, modulesError, refreshModules } = useStore()
  const go = useNavigate()
  const { data, err, reload } = useLoad(listProjects, 0)
  const s = useStart()
  const rows = data?.projects ?? [], n = overview(rows)
  const waiting = rows.filter((r) => !r.moved && (r.status === 'waiting' || r.status === 'blocked' || r.status === 'failed')), wrong = rows.filter((r) => r.metrics && !r.metrics.all_match)
  const figures: [string, number | null, string, string][] = [
    ['Programs in projects', data && n.projects, modules.length ? `${modules.length} more to choose from` : '', ''],
    ['Verified and approved', data && n.verified, 'for the tests that ran', n.verified ? 'text-pass' : ''],
    ['Waiting for an engineer', data && n.waiting, n.waiting ? 'see below' : 'nothing waits', n.waiting ? 'text-warn' : ''],
    ['Failed verification cases', data && n.failed, n.failed ? `in ${n.failedIn} project${n.failedIn > 1 ? 's' : ''}` : rows.some((r) => r.metrics) ? 'in current comparisons' : 'nothing compared yet', n.failed ? 'text-fail' : ''],
  ]
  return (
    <div className="px-4 lg:px-8 py-7 space-y-6 max-w-[1320px]">
      <header className="space-y-4">
        <div><h1 className="text-3xl leading-tight">Change old COBOL with evidence</h1><p className="text-muted mt-1 max-w-2xl">Choose a program. LegacyGuard explains it, finds its business rules, converts it, and runs the old and the new program on the same inputs.</p></div>
        <div className="flex flex-wrap gap-3 items-center">
          <Link className={buttonClass()} to="/modernize">Start new modernization</Link>
          {data && !data.own_code ? <Link className={buttonClass('secondary')} to="/programs">Upload a COBOL program</Link> : <UploadButton s={s} own={data?.own_code} label="Upload a COBOL project" />}
          <Link className={buttonClass('secondary')} to="/programs">Browse sample programs</Link>
        </div>
        {data && !data.own_code && <p className="text-sm text-muted">This server runs the bundled programs only. An uploaded file is recognised, and a CardDemo program is loaded.</p>}
        <ErrorPanel error={s.err} />
      </header>

      <ErrorPanel error={err} onRetry={reload} />
      {modulesError && <ErrorPanel error={modulesError} onRetry={refreshModules} />}
      <dl className="grid grid-cols-2 lg:grid-cols-4 bg-surface border border-rule rounded-lg divide-line max-lg:divide-y lg:divide-x">
        {figures.map(([k, v, more, tone]) => <div key={k} className="px-5 py-3"><dt className="text-sm text-muted">{k}</dt><dd><span className={`text-2xl font-semibold tnum ${tone}`}>{v ?? '-'}</span> <span className="text-sm text-muted">{more}</span></dd></div>)}
      </dl>

      {(waiting.length > 0 || wrong.length > 0) && <div className="grid xl:grid-cols-2 gap-5 items-start">
        <Panel title="Needs an engineer" actions={<Link className="text-sm text-accent underline" to="/reviews">Open the review queue</Link>}>
          {!waiting.length ? <Empty>No project waits for a decision.</Empty> : <ul>{waiting.slice(0, 5).map((r) => { const h = HELP[r.current_stage ?? '']; return (
            <li key={r.project_id} className="px-4 py-3 border-b last:border-0 border-line flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
              <span className="flex-1 min-w-56"><b>{r.name}</b> <span className="text-muted">{STAGES.find((x) => x.steps.includes(r.current_stage ?? ''))?.title}</span><span className="block text-muted">{h?.why ?? 'The run stopped here.'}</span></span>
              <Button variant="secondary" onClick={() => go(`/modernize/${r.project_id}${h ? `/${h.tab}` : ''}`)}>{h?.label ?? 'Open'}</Button>
            </li>) })}</ul>}
        </Panel>
        <Panel title="Verification failures">
          {!wrong.length ? <Empty>No test differs in the current comparisons.</Empty> : <ul>{wrong.slice(0, 5).map((r) => (
            <li key={r.project_id} className="px-4 py-3 border-b last:border-0 border-line flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
              <span className="flex-1 min-w-56"><b>{r.name}</b><span className="block text-fail font-medium">{r.metrics!.total - r.metrics!.passed} of {r.metrics!.total} tests do not match</span></span>
              <Button variant="secondary" onClick={() => go(`/modernize/${r.project_id}/failures`)}>See why</Button>
            </li>))}</ul>}
        </Panel>
      </div>}

      <Panel title="Recent projects" actions={<Link className="text-sm text-accent underline" to="/projects">All projects</Link>}>{!data ? err ? <Empty>The project list could not be loaded.</Empty> : <SkeletonRows rows={3} /> : <ProjectTable projects={rows.slice(0, 5)} />}</Panel>

      <section aria-label="Guided tour" className="border border-rule rounded-lg bg-surface px-5 py-4 text-sm">
        <h2 className="text-lg font-semibold">See it work on a sample program</h2>
        <p className="text-muted mt-0.5 mb-3">Each opens as a project. Then press Start Modernization and follow the five stages. The companies are made up; the runs are real.</p>
        <div className="flex flex-wrap gap-3">
          {TOUR.map(([sample, name, what]) => <button key={sample} disabled={!!s.busy} onClick={() => s.make(sample, { sample })} className="text-left border border-rule rounded-md px-4 py-2 hover:bg-elevated disabled:opacity-40"><b className="block">{name}</b><span className="text-muted">{what}</span></button>)}
          <button disabled={!!s.busy} onClick={() => s.make('example', { example: 'withdraw' })} className="text-left border border-rule rounded-md px-4 py-2 hover:bg-elevated disabled:opacity-40"><b className="block">Withdrawal</b><span className="text-muted">40 lines, with a planted mistake to find</span></button>
        </div>
      </section>
    </div>
  )
}
