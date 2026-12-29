import { useCallback, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { WithState } from '../knowledge/state'
import { api } from '../api'
import { currentProject, useAdvanced } from '../saved'
import { Button, Chip, Empty, ErrorPanel, Panel, SkeletonRows, buttonClass } from '../ui'
import { DocumentsTab, HistoryTab, TraceabilityTab } from './modernize/check'
import { fileUrl, get, listProjects, post, type Pipeline, type Project, type Readiness, type Rules } from './modernize/client'
import { FIELD, Figures, Status, day, savedName, useLoad, words } from './modernize/parts'
import { projectVerdict } from './modernize/stages'
import { CoverageTab, LogsTab, RepairsTab, RiskAndDomain, StrengthTab, SummaryTab, VerifyTab, plain } from './modernize/views'
import { Storage, Security } from './Settings'

const PARTS = [['technical', 'Technical analysis'], ['conversion', 'Conversion'], ['verification', 'Verification'], ['coverage', 'Coverage'], ['strength', 'Test strength'], ['traceability', 'Traceability'], ['runtime', 'Runtime details'], ['history', 'History'], ['security', 'Security and storage']] as const

/** Every report in one place: a page for people who decide, and the evidence for people who check. */
export default function Reports() {
  const list = useLoad(listProjects, 0), saved = currentProject.use(), advanced = useAdvanced()
  const [q, setQ] = useSearchParams()
  const id = list.data?.projects.find((p) => p.project_id === (q.get('project') ?? saved))?.project_id ?? list.data?.projects[0]?.project_id ?? ''
  const view = q.get('view') ?? (advanced ? 'technical' : 'executive')
  const set = (k: string, v: string) => setQ((o) => { const n = new URLSearchParams(o); n.set(k, v); return n }, { replace: true })
  return (
    <div className="px-4 lg:px-8 py-7 space-y-5 max-w-[1400px]">
      <header className="flex flex-wrap items-end gap-4"><div className="flex-1 min-w-72"><h1 className="text-3xl leading-tight">Reports</h1><p className="text-muted mt-1 max-w-2xl">Written from stored results. A number that was not measured is not shown.</p></div>
        {list.data && list.data.projects.length > 0 && <label className="text-sm"><span className="block text-muted mb-1">Project</span><select className={`${FIELD} w-72 max-w-full`} value={id} onChange={(e) => { currentProject.set(e.target.value); set('project', e.target.value) }}>{list.data.projects.map((p) => <option key={p.project_id} value={p.project_id}>{p.name} ({p.project_id})</option>)}</select></label>}
        <div role="group" aria-label="View" className="inline-flex border border-rule rounded-md overflow-hidden">{[['executive', 'Executive view'], ['technical', 'Technical view']].map(([k, l]) => <button key={k} aria-pressed={view === k} onClick={() => set('view', k)} className={`h-9 px-4 text-sm font-semibold ${view === k ? 'bg-ink text-surface' : 'bg-surface hover:bg-elevated'}`}>{l}</button>)}</div></header>
      <ErrorPanel error={list.err} onRetry={list.reload} />
      {!list.data ? !list.err && <SkeletonRows /> : id ? <One key={id} id={id} view={view} part={q.get('part') ?? 'technical'} pick={(k) => set('part', k)} /> : <Panel><Empty>There is no project to report on yet. <Link className="text-accent underline" to="/modernize">Start one</Link></Empty></Panel>}
      <Panel title="Other reports"><ul className="divide-y divide-line text-sm">
        <li className="px-4 py-3 flex flex-wrap items-center gap-3"><span className="flex-1 min-w-64"><b>Program report</b><span className="block text-muted">Coverage, runs and evaluation of the CardDemo program chosen in the Test lab, as a page, PDF or HTML, with its test pack.</span></span><Link className={buttonClass('secondary')} to="/report">Open</Link></li>
        <li className="px-4 py-3 flex flex-wrap items-center gap-3"><span className="flex-1 min-w-64"><b>All programs</b><span className="block text-muted">Coverage and verification of all CardDemo programs, with their calls. It runs every comparison again, so it takes a moment.</span></span><Link className={buttonClass('secondary')} to="/portfolio">Open</Link><a className={buttonClass('secondary')} href={api.portfolioPdfUrl()} download>PDF</a></li>
      </ul></Panel>
    </div>
  )
}

function One({ id, view, part, pick }: { id: string; view: string; part: string; pick: (k: string) => void }) {
  const go = useNavigate()
  const [tick, setTick] = useState(0)
  const changed = useCallback(() => setTick((n) => n + 1), [])
  const { data, err, reload } = useLoad(() => Promise.all([get<Project>(id), get<Pipeline>(id, '/pipeline/status')]), tick)
  if (!data) return err ? <ErrorPanel error={err} onRetry={reload} /> : <SkeletonRows />
  const [p, run] = data, open = (t: string) => go(`/modernize/${id}${t && `/${t}`}`), props = { p, who: savedName().trim(), tick, changed, open }
  if (view === 'executive') return <Executive {...props} run={run} />
  return (
    <div className="grid lg:grid-cols-[13rem_1fr] gap-5 items-start">
      <nav aria-label="Parts of the report" className="flex lg:block overflow-x-auto border border-rule rounded-lg bg-surface">{PARTS.map(([k, l]) => <button key={k} aria-current={part === k ? 'page' : undefined} onClick={() => pick(k)} className={`block lg:w-full text-left px-4 py-2 text-sm whitespace-nowrap ${part === k ? 'bg-tint text-accent font-semibold' : 'hover:bg-elevated'}`}>{l}</button>)}</nav>
      <div className="min-w-0 space-y-4">
        {part === 'technical' && <SummaryTab {...props} />}{part === 'conversion' && <><Panel title="Current code"><p className="px-4 py-3 text-sm">{p.conversion ? <>{p.conversion.label}, version {p.conversion.version}. <button className="text-accent underline" onClick={() => open('code')}>See it beside the source</button></> : 'Not converted yet.'}</p></Panel><RepairsTab {...props} /></>}{part === 'verification' && <VerifyTab {...props} />}{part === 'coverage' && <CoverageTab {...props} />}{part === 'strength' && <StrengthTab {...props} />}
        {part === 'traceability' && <TraceabilityTab {...props} />}{part === 'runtime' && <LogsTab {...props} run={run} />}{part === 'history' && <HistoryTab {...props} />}{part === 'security' && <><Security /><Storage /></>}
      </div>
    </div>
  )
}

function Executive({ run, ...props }: Parameters<typeof SummaryTab>[0] & { run: Pipeline }) {
  const { p, tick, open, who, changed } = props, v = projectVerdict(p, run)
  const { data, err, reload } = useLoad(() => Promise.all([get<Readiness>(p.project_id, '/approval'), get<Rules>(p.project_id, '/rules')]), tick)
  const made = useLoad(() => get<{ document: { stale: string[] } | null }>(p.project_id, '/documentation'), tick)
  const [full, setFull] = useState(false), [busy, setBusy] = useState(false), [fail, setFail] = useState<unknown>(null)
  if (!data) return err ? <ErrorPanel error={err} onRetry={reload} /> : <SkeletonRows />
  const [ready, { rules }] = data, d = ready.decision
  const write = async () => { setBusy(true); setFail(null); try { await post(p.project_id, '/documentation/generate', { actor: who }); changed() } catch (e) { setFail(e) } finally { setBusy(false) } }
  const doc = made.data?.document
  return (
    <div className="space-y-4">
      <Panel title={p.name} actions={<>{doc && <a className={buttonClass('secondary')} href={fileUrl(p.project_id, '/export')} download>Download everything</a>}<Button variant={doc && !doc.stale.length ? 'secondary' : 'primary'} disabled={busy || p.busy} onClick={write}>{busy ? 'Writing…' : doc ? 'Write the documents again' : 'Write the documents'}</Button><Button variant="secondary" onClick={() => setFull(!full)}>{full ? 'Close the documents' : 'Read the documents'}</Button></>}>
        <div className="p-5 space-y-3"><p><Chip tone={v.tone}>{v.text}</Chip></p><p className="text-[15px] max-w-3xl">{plain(p)}</p>
          <p className="text-[15px] max-w-3xl">{ready.metrics ? `${ready.metrics.passed} of ${ready.metrics.total} tests give the same result in the original and in version ${ready.conversion_version} of the new code${p.parity?.stale.length ? ', but this comparison is out of date' : ''}. This is evidence within the tested inputs.` : 'The new code was not compared with the original yet, so nothing is verified.'}</p>
          {d ? <p className="text-sm">{d.valid ? '' : 'No longer valid: '}<b>{words(d.decision)} by {d.actor}</b>, {day(d.created_at)}. {d.comment}</p> : <p className="text-sm text-muted">Nobody has made the final decision yet.</p>}<ErrorPanel error={fail} /></div>
        {ready.metrics && <div className="border-t border-line"><Figures m={ready.metrics} /></div>}</Panel>
      {full && <DocumentsTab {...props} />}
      <div className="grid lg:grid-cols-2 gap-4 items-start">
        <Panel title="Open before approval"><div className="p-4 text-sm space-y-3">{!ready.blocking.length && !ready.open.length && <p>Nothing is open.</p>}{ready.blocking.length > 0 && <div><h3 className="font-semibold text-fail">Must be solved</h3><ul className="list-disc pl-5">{ready.blocking.map((x) => <li key={x}>{x}</li>)}</ul></div>}{ready.open.length > 0 && <div><h3 className="font-semibold text-warn">Should be known</h3><ul className="list-disc pl-5">{ready.open.map((x) => <li key={x}>{x}</li>)}</ul></div>}</div></Panel>
        <Panel title="Known limits"><ul className="p-4 pl-9 text-sm list-disc">{ready.limits.map((x) => <li key={x}>{x}</li>)}</ul></Panel>
      </div>
      <WithState id={p.project_id} source={p.files[0].content} tick={tick} open={open}>{(s) => <RiskAndDomain s={s} />}</WithState>
      <Panel title={`Business rules: ${ready.rules.approved} approved, ${ready.rules.pending} open, ${ready.rules.rejected} rejected`} actions={<Button variant="secondary" onClick={() => open('rules')}>Open the rules</Button>}>{!rules.length ? <Empty>No rules are recorded yet.</Empty> : <table className="data"><thead><tr><th>Rule</th><th>What it says</th><th>Review</th></tr></thead><tbody>{rules.map((r) => <tr key={r.rule_id}><td className="font-mono">{r.rule_id}</td><td>{r.title}</td><td><Status of={r.review_status} text={r.review_status === 'pending' ? 'Not reviewed' : undefined} />{r.reviewer_id && <span className="text-muted"> {r.reviewer_id}</span>}</td></tr>)}</tbody></table>}</Panel>
    </div>
  )
}
