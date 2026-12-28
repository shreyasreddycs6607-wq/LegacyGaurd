import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { readFiles } from '../recognised'
import { useStore } from '../store'
import { Button, Chip, Empty, ErrorPanel, Panel, SkeletonRows } from '../ui'
import { CodeTab, PipelineTab, RulesTab, TestsTab } from './modernize/build'
import { ApprovalTab, ComparisonTab, DocumentsTab, FailuresTab, HistoryTab, TraceabilityTab } from './modernize/check'
import { createProject, get, listProjects, listSamples, post, type Pipeline, type Project, type Runtimes } from './modernize/client'
import { Code, FIELD, Status, day, saveName, savedName, share, useAct, useLoad, words } from './modernize/parts'

const TABS = [['', 'Pipeline'], ['source', 'Source'], ['rules', 'Rules'], ['code', 'Code'], ['tests', 'Tests'], ['comparison', 'Comparison'], ['failures', 'Failures'], ['traceability', 'Traceability'], ['approval', 'Approval'], ['documents', 'Documents'], ['history', 'History']] as const

/** One old program, from upload to an engineer's decision. */
export default function Modernize() {
  const { id } = useParams()
  return id ? <Workspace key={id} id={id} /> : <Projects />
}

/** What is missing on this server, or that everything is there. */
export function Engines({ r }: { r: Runtimes }) {
  const bad = [!r.cobol.ready && r.cobol.reason, !r.python.ready && r.python.reason, !r.isolation.safe && r.isolation.text].filter(Boolean)
  return <p className="text-sm">{bad.length ? <span className="text-fail font-medium">Programs cannot run here. {bad.join(' ')}</span> : <><Chip tone="pass">Both runtimes ready</Chip> <span className="text-muted ml-2">{r.cobol.version}, {r.python.version}. {r.isolation.text}</span></>}<span className="block text-muted mt-1">{r.note}</span></p>
}

function Projects() {
  const go = useNavigate()
  const { data, err, reload } = useLoad(listProjects, 0)
  const { busy, err: actErr, act } = useAct(() => {})
  const [module, setModule] = useState('CBACT04C')
  const samples = useLoad(listSamples, 0)
  const [sample, setSample] = useState('banking/LOANELIG')
  const make = (name: string, body: object) => act(name, async () => { const p = await createProject({ ...body, actor: savedName() }); go(`/modernize/${p.project_id}`) })
  const upload = (files: File[]) => files.length && act('upload', async () => { const f = await readFiles(files, null); const p = await createProject({ source: f.source, file_name: f.name, copybooks: f.copybooks, actor: savedName() }); go(`/modernize/${p.project_id}`) })
  return (
    <div className="px-4 lg:px-10 py-8 space-y-5 max-w-[1500px]">
      <h1 className="text-[2.4rem] leading-tight">Modernize a program, step by step</h1>
      <p className="text-muted max-w-3xl">From the COBOL source to Python that an engineer approved. Both programs run on the same tests, and every rule, version, result and decision is kept.</p>
      <ErrorPanel error={actErr} />
      {data && <Engines r={data.runtimes} />}
      <Panel title="Start a project"><div className="p-4 grid md:grid-cols-2 xl:grid-cols-4 gap-6 text-sm">
        <div className="space-y-2"><h3 className="font-semibold">The banking example</h3><p className="text-muted">A withdrawal in 40 lines: a small program that shows every step.</p><Button disabled={!!busy} onClick={() => make('example', { example: 'withdraw' })}>Use the withdrawal example</Button></div>
        <div className="space-y-2"><h3 className="font-semibold">A sample company</h3><p className="text-muted">Banking, payroll or insurance, with limits in copybooks.</p>{samples.err ? <ErrorPanel error={samples.err} onRetry={samples.reload} /> : <div className="flex gap-2"><select aria-label="Sample program" className={FIELD} value={sample} onChange={(e) => setSample(e.target.value)}>{(samples.data ?? []).map((d) => <optgroup key={d.domain} label={d.title}>{d.programs.map((m) => <option key={m} value={`${d.domain}/${m}`}>{m}</option>)}</optgroup>)}</select><Button variant="secondary" disabled={!!busy || !samples.data} onClick={() => make('sample', { sample })}>Use it</Button></div>}</div>
        <div className="space-y-2"><h3 className="font-semibold">A CardDemo batch program</h3><p className="text-muted">Real batch programs with record files.</p><div className="flex gap-2"><select aria-label="CardDemo program" className={FIELD} value={module} onChange={(e) => setModule(e.target.value)}>{(data?.programs ?? [module]).map((m) => <option key={m}>{m}</option>)}</select><Button variant="secondary" disabled={!!busy} onClick={() => make('module', { module })}>Use it</Button></div></div>
        <div className="space-y-2"><h3 className="font-semibold">Your own program</h3><p className="text-muted">{data?.accounts ? <>In your private workspace: <Link className="text-accent underline" to="/privacy">sign in and add it there</Link>.</> : data && !data.own_code ? 'Off on this server. Run LegacyGuard yourself with LG_OWN_CODE=1.' : 'One COBOL file with its copybooks. The AI model reads it, so use only code you may share.'}</p><label className={`h-9 px-4 rounded-md border border-rule text-sm font-semibold inline-flex items-center focus-within:outline-2 ${busy || !data?.own_code ? 'opacity-40' : 'cursor-pointer hover:bg-elevated'}`}>Upload files<input type="file" multiple className="sr-only" disabled={!!busy || !data?.own_code} onChange={(e) => { upload(Array.from(e.target.files ?? [])); e.target.value = '' }} /></label></div>
      </div></Panel>
      <Panel title="Projects">{err ? <div className="p-4"><ErrorPanel error={err} onRetry={reload} /></div> : !data ? <SkeletonRows rows={3} /> : !data.projects.length ? <Empty>No projects yet.</Empty> : (
        <table className="data"><thead><tr><th>Program</th><th>Pipeline</th><th>Tests that match</th><th>Source</th><th>Started</th></tr></thead><tbody>{data.projects.map((p) => <tr key={p.project_id}><td><Link className="text-accent underline font-semibold" to={`/modernize/${p.project_id}`}>{p.name}</Link></td><td>{p.status ? <Status of={p.status} /> : 'Not started'}</td><td>{p.metrics ? share(p.metrics.passed, p.metrics.comparable, p.metrics.parity_pct) : 'Not compared'}</td><td className="font-mono">{p.source_revision}</td><td>{day(p.created_at)}</td></tr>)}</tbody></table>)}</Panel>
      {data && !data.knowledge.connected && <p className="text-sm text-muted">{data.knowledge.reason}</p>}
    </div>
  )
}

function Workspace({ id }: { id: string }) {
  const { ai } = useStore()
  const { tab = '' } = useParams()
  const go = useNavigate()
  const [tick, setTick] = useState(0)
  const [who, setWho] = useState(savedName)
  const p = useLoad(() => get<Project>(id), tick)
  const own = useLoad(listProjects, 0)
  const [run, setRun] = useState<Pipeline | null>(null)
  const [runErr, setRunErr] = useState<unknown>(null)
  const changed = useCallback(() => setTick((n) => n + 1), [])
  useEffect(() => {
    let stop = false, timer = 0, was = false
    const poll = () => get<Pipeline>(id, '/pipeline/status').then((r) => {
      if (stop) return
      setRun(r); setRunErr(null)
      if (r.status === 'running') { was = true; timer = window.setTimeout(poll, 1000) } else if (was) changed() // it stopped: every tab has something new
    }).catch((e) => { if (!stop) setRunErr(e) })
    poll()
    return () => { stop = true; clearTimeout(timer) }
  }, [id, tick, changed])
  if (!p.data) return <div className="p-8">{p.err ? <><ErrorPanel error={p.err} onRetry={p.reload} /><Link className="text-accent underline block mt-3" to="/modernize">All projects</Link></> : <SkeletonRows />}</div>
  const d = p.data, open = (t: string) => go(`/modernize/${id}${t && `/${t}`}`)
  const props = { p: d, who: own.data?.signed_in || who.trim(), tick, changed, open }
  const waits: Record<string, boolean> = { rules: run?.status === 'waiting' && run.current_stage === 'review', failures: !!d.parity && !d.parity.metrics.all_match, approval: run?.status === 'waiting' && run.current_stage === 'approval' }
  return (
    <div className="px-4 lg:px-8 py-5 space-y-4 max-w-[1600px]">
      <div className="flex flex-wrap items-end gap-x-5 gap-y-3">
        <div className="flex-1 min-w-64"><Link className="text-sm text-accent underline" to="/modernize">All projects</Link><h1 className="text-3xl leading-tight">{d.name}</h1>
          <p className="text-sm text-muted mt-1">Source {d.source_revision}. {d.conversion ? `Code version ${d.conversion.version}.` : 'Not converted yet.'} {d.suite ? `${d.suite.tests} tests.` : ''} {d.parity ? `${d.parity.metrics.passed} of ${d.parity.metrics.total} match${d.parity.stale.length ? ' (out of date)' : ''}.` : ''} {d.approval ? `${d.approval.valid ? '' : 'No longer valid: '}${words(d.approval.decision)} by ${d.approval.actor}.` : ''}</p></div>
        {own.data?.signed_in ? <p className="text-sm text-muted">Signed in as {own.data.signed_in}</p> : <label className="text-sm"><span className="block text-muted mb-1">Your name, for decisions and the history</span><input className={`${FIELD} w-64`} value={who} placeholder="Name of the engineer" onChange={(e) => { setWho(e.target.value); saveName(e.target.value) }} /></label>}
      </div>
      <nav aria-label="Project" className="flex overflow-x-auto overflow-y-hidden [scrollbar-width:thin] border-b border-rule">{TABS.map(([k, label]) => <button key={k} aria-current={tab === k ? 'page' : undefined} onClick={() => open(k)} className={`px-3.5 py-2 text-sm whitespace-nowrap border-b-[3px] ${tab === k ? 'border-accent text-accent font-semibold' : 'border-transparent text-muted hover:text-ink'}`}>{label}{waits[k] && <span role="img" aria-label="needs attention" className="inline-block w-2 h-2 rounded-full bg-warn ml-1.5 align-middle" />}</button>)}</nav>
      <ErrorPanel error={runErr ?? p.err} onRetry={changed} />
      {d.busy && tab !== '' && <p role="status" className="text-sm font-medium text-accent">The pipeline is running. Changes are possible again when it stops.</p>}
      {tab === '' && <PipelineTab {...props} run={run} />}
      {tab === 'source' && <SourceTab {...props} ownCode={!!own.data?.own_code || !!own.data?.signed_in} />}
      {tab === 'rules' && <RulesTab {...props} />}
      {tab === 'code' && <CodeTab {...props} ownCode={!!own.data?.own_code} />}
      {tab === 'tests' && <TestsTab {...props} ai={ai} />}
      {tab === 'comparison' && <ComparisonTab {...props} />}
      {tab === 'failures' && <FailuresTab {...props} ai={ai} />}
      {tab === 'traceability' && <TraceabilityTab {...props} />}
      {tab === 'approval' && <ApprovalTab {...props} />}
      {tab === 'documents' && <DocumentsTab {...props} />}
      {tab === 'history' && <HistoryTab {...props} />}
    </div>
  )
}

function SourceTab({ p, who, changed, ownCode }: { p: Project; who: string; changed: () => void; ownCode: boolean }) {
  const [text, setText] = useState<string | null>(null)
  const { busy, err, act } = useAct(() => { changed(); setText(null) })
  const [why, setWhy] = useState('')
  const a = p.analysis, bad = [...a.unsupported.map((x) => `Uses ${x}, which cannot run here.`), ...a.unresolved.map((x) => `Missing: ${x}.`), ...a.warnings]
  return (
    <div className="space-y-4">
      <ErrorPanel error={err} />
      <p className="text-sm">{a.program_id}: {a.lines} lines, {a.paragraphs.length} paragraphs, {a.branches.length} conditions. {bad.map((b) => <span key={b} className="text-warn font-medium">{b} </span>)}</p>
      <Panel title={p.files[0].file_name} actions={ownCode && <Button variant="secondary" onClick={() => setText(text == null ? p.files[0].content : null)}>{text == null ? 'Change the source' : 'Close the editor'}</Button>}>
        {text == null ? <Code text={p.files[0].content} label="COBOL source" /> : <div className="p-4 space-y-3 text-sm"><textarea wrap="off" rows={26} spellCheck={false} aria-label="COBOL source" className="w-full font-mono text-[13px] leading-5 border border-rule rounded-md p-3" value={text} onChange={(e) => setText(e.target.value)} />
          <label className="block"><span className="text-muted block mb-1">Why it changes</span><input className={`${FIELD} w-full`} value={why} onChange={(e) => setWhy(e.target.value)} /></label>
          <p className="text-muted">Results made from the version before stay in the history and are shown as out of date.</p><Button disabled={!!busy || text === p.files[0].content} onClick={() => act('save', () => post(p.project_id, '/source', { source: text, reason: why, actor: who }))}>Save as a new version</Button></div>}
      </Panel>
      {p.files.slice(1).map((f) => <Panel key={f.file_name} title={f.file_name}><Code text={f.content} label={f.file_name} /></Panel>)}
      {p.revisions.length > 1 && <Panel title="Versions of the source"><table className="data"><tbody>{p.revisions.map((r) => <tr key={r.source_revision}><td className="font-mono">{r.source_revision}</td><td>{day(r.created_at)}</td><td>{r.reason || '-'}</td></tr>)}</tbody></table></Panel>}
    </div>
  )
}
