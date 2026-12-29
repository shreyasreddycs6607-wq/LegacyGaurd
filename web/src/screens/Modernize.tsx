import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { ApiError } from '../api'
import { currentProject, useAdvanced } from '../saved'
import { useStore } from '../store'
import { Button, Chip, ErrorPanel, Panel, SkeletonRows, buttonClass } from '../ui'
import { CodeTab, RulesTab, TestsTab } from './modernize/build'
import { ApprovalTab, ComparisonTab, DocumentsTab, FailuresTab, HistoryTab, TraceabilityTab } from './modernize/check'
import { get, listProjects, post, type Pipeline, type Project, type Runtimes } from './modernize/client'
import { Code, FIELD, day, Reviewer, savedName, useAct, useLoad, words } from './modernize/parts'
import { HELP, STAGES, STATE_WORDS, halted, hasMoved, partOf, projectVerdict, stageOf, stageStates, type StageState } from './modernize/stages'
import { ProjectTable, StartProject } from './modernize/start'
import { AskTab, CoverageTab, DependenciesTab, LogsTab, OverviewTab, PoliciesTab, ProcessesTab, RepairsTab, StrengthTab, SummaryTab, VerifyTab } from './modernize/views'

/** One old program, from upload to an engineer's decision. */
export default function Modernize() {
  const { id } = useParams()
  return id ? <Workspace key={id} id={id} /> : <Begin />
}

/** What is missing on this server, or that everything is there. */
export function Engines({ r }: { r: Runtimes }) {
  const bad = [!r.cobol.ready && r.cobol.reason, !r.python.ready && r.python.reason, !r.isolation.safe && r.isolation.text].filter(Boolean)
  return <p className="text-sm">{bad.length ? <span className="text-fail font-medium">Programs cannot run here. {bad.join(' ')}</span> : <><Chip tone="pass">Both runtimes ready</Chip> <span className="text-muted ml-2">{r.cobol.version}, {r.python.version}. {r.isolation.text}</span></>}<span className="block text-muted mt-1">{r.note}</span></p>
}

/** Where a modernization begins: go on with the last project, or start another. */
function Begin() {
  const { data, err, reload } = useLoad(listProjects, 0)
  const last = data?.projects.find((p) => p.project_id === currentProject.get())
  return (
    <div className="px-4 lg:px-8 py-7 space-y-5 max-w-[1320px]">
      <header><h1 className="text-3xl leading-tight">Modernize a program</h1><p className="text-muted mt-1 max-w-3xl">Five stages, from the COBOL source to new code that an engineer approved. Every rule, version, result and decision is kept.</p></header>
      {last && <p className="bg-tint border border-tint-border rounded-md px-4 py-3 flex flex-wrap items-center gap-3"><span className="flex-1">You last worked on <b>{last.name}</b>.</span><Link className={buttonClass()} to={`/modernize/${last.project_id}`}>Continue with {last.name}</Link></p>}
      <StartProject data={data} />
      {data && <Engines r={data.runtimes} />}
      <Panel title="Projects">{err ? <div className="p-4"><ErrorPanel error={err} onRetry={reload} /></div> : !data ? <SkeletonRows rows={3} /> : <ProjectTable projects={data.projects} chosen={last?.project_id} />}</Panel>
      {data && !data.knowledge.connected && <p className="text-sm text-muted">{data.knowledge.reason}</p>}
    </div>
  )
}

function Workspace({ id }: { id: string }) {
  const { ai } = useStore()
  const { tab = '' } = useParams()
  const go = useNavigate()
  const advanced = useAdvanced()
  const [more, setMore] = useState(false)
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
  const found = !!p.data, gone = p.err instanceof ApiError && p.err.code === 'not_found'
  useEffect(() => { if (found) currentProject.set(id); else if (gone && currentProject.get() === id) currentProject.set('') }, [id, found, gone])
  if (!p.data) return <div className="p-8">{gone ? <><p className="font-semibold">There is no project {id} on this server.</p><p className="text-muted">A restart of the demo server clears its projects.</p></> : p.err ? <ErrorPanel error={p.err} onRetry={p.reload} /> : <SkeletonRows />}{p.err != null && <Link className="text-accent underline block mt-3" to="/projects">All projects</Link>}</div>
  const d = p.data, open = (t: string) => go(`/modernize/${id}${t && `/${t}`}`)
  const props = { p: d, who: who.trim(), tick, changed, open }
  const stage = stageOf(tab), part = partOf(tab)?.tab ?? '', states = stageStates(d, run), v = projectVerdict(d, run)
  const hidden = stage?.parts.filter((x) => x.advanced && x.tab !== part) ?? [], all = advanced || more
  const help = HELP[run?.current_stage ?? ''], moved = hasMoved(run), still = tab !== '' && halted(run) && help && (moved || help.tab !== part)
  const at = 'px-3 py-2 text-sm whitespace-nowrap border-b-[3px]', on = 'border-accent text-accent font-semibold', off = 'border-transparent text-muted hover:text-ink'
  return (
    <div className="px-4 lg:px-8 py-5 space-y-4 max-w-[1600px]">
      <div className="flex flex-wrap items-end gap-x-5 gap-y-3">
        <div className="flex-1 min-w-64"><div className="flex flex-wrap items-center gap-x-3 gap-y-1"><h1 className="text-3xl leading-tight">{d.name}</h1><Chip tone={v.tone}>{v.text}</Chip></div>
          <p className="text-sm text-muted mt-1">{d.conversion ? `Code version ${d.conversion.version}.` : 'Not converted yet.'} {d.suite ? `${d.suite.tests} tests.` : 'No tests yet.'} {d.parity ? `${d.parity.metrics.passed} of ${d.parity.metrics.total} match${d.parity.stale.length ? ' (out of date)' : ''}.` : ''} {d.approval ? `${d.approval.valid ? '' : 'No longer valid: '}${words(d.approval.decision)} by ${d.approval.actor}.` : ''}{advanced && <span className="font-mono"> {d.project_id}, source {d.source_revision}</span>} <Link className="text-accent underline" to="/projects">Change project</Link></p></div>
        <Reviewer who={who} setWho={setWho} />
      </div>
      <nav aria-label="Stages" className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 border border-rule rounded-lg bg-surface overflow-hidden">
        <StageLink title="Overview" note={run?.status === 'running' ? 'Running' : 'Start and progress'} here={!tab} onClick={() => open('')} />
        {STAGES.map((s, i) => <StageLink key={s.id} n={i + 1} title={s.title} note={STATE_WORDS[states[s.id]]} state={states[s.id]} here={stage === s} onClick={() => { setMore(false); open(s.parts[0].tab) }} />)}
      </nav>
      {stage && stage.parts.length > 1 && <nav aria-label={stage.title} className="flex overflow-x-auto overflow-y-hidden [scrollbar-width:thin] border-b border-rule">
        {stage.parts.filter((x) => all || !x.advanced || x.tab === part).map((x) => <button key={x.tab} title={x.term} aria-current={part === x.tab ? 'page' : undefined} onClick={() => open(x.tab)} className={`${at} ${part === x.tab ? on : off}`}>{x.label}</button>)}
        {!all && hidden.length > 0 && <button onClick={() => setMore(true)} aria-expanded={false} className={`${at} ${off} underline`}>More: {hidden.map((x) => x.label.toLowerCase()).join(', ')}</button>}
      </nav>}
      <ErrorPanel error={runErr ?? p.err} onRetry={changed} />
      {d.busy && tab !== '' && <p role="status" className="text-sm font-medium text-accent">The pipeline is running. Changes are possible again when it stops.</p>}
      {still && <p role="status" className="border border-warn-border bg-warn-bg rounded-md px-4 py-2.5 text-sm flex flex-wrap items-center gap-3"><span className="flex-1">{moved ? 'Something was decided or changed since the run stopped.' : <><b>{run!.status === 'waiting' ? 'An engineer is needed.' : 'The run stopped.'}</b> {help.why}</>}</span><button className="text-accent underline font-medium" onClick={() => open(moved ? '' : help.tab)}>{moved ? 'Continue the pipeline' : help.label}</button></p>}
      {(() => { switch (part) {
        case '': return <OverviewTab {...props} run={run} />
        case 'understand': return <SummaryTab {...props} />
        case 'source': return <SourceTab {...props} ownCode={!!own.data?.own_code} />
        case 'dependencies': return <DependenciesTab {...props} />
        case 'rules': return <RulesTab key={window.location.search} {...props} />
        case 'processes': return <ProcessesTab {...props} />
        case 'policies': return <PoliciesTab {...props} />
        case 'ask': return <AskTab {...props} />
        case 'code': return <CodeTab {...props} ownCode={!!own.data?.own_code} />
        case 'verify': return <VerifyTab {...props} />
        case 'tests': return <TestsTab {...props} ai={ai} />
        case 'failures': return <FailuresTab {...props} ai={ai} />
        case 'comparison': return <ComparisonTab {...props} />
        case 'coverage': return <CoverageTab {...props} />
        case 'strength': return <StrengthTab {...props} />
        case 'repairs': return <RepairsTab {...props} />
        case 'logs': return <LogsTab {...props} run={run} />
        case 'approval': return <ApprovalTab {...props} />
        case 'documents': return <DocumentsTab {...props} />
        case 'traceability': return <TraceabilityTab {...props} />
        case 'history': return <HistoryTab {...props} />
      } })()}
    </div>
  )
}

const DOT: Record<StageState, string> = { todo: 'border-rule', running: 'border-accent bg-accent going', waiting: 'border-warn bg-warn', failed: 'border-fail bg-fail', stale: 'border-warn', started: 'border-accent', done: 'border-pass bg-pass' }
function StageLink({ n, title, note, state, here, onClick }: { n?: number; title: string; note: string; state?: StageState; here: boolean; onClick: () => void }) {
  return <button onClick={onClick} aria-current={here ? 'step' : undefined} className={`text-left px-4 py-2.5 border-line border-b lg:border-b-0 border-r last:border-r-0 ${here ? 'bg-tint shadow-[inset_0_-3px_0_var(--color-accent)]' : 'hover:bg-elevated'}`}>
    <span className={`block text-sm font-semibold ${here ? 'text-accent' : ''}`}>{n && `${n}. `}{title}</span><span className="flex items-center gap-1.5 text-xs text-muted mt-0.5">{state && <span aria-hidden="true" className={`w-2 h-2 rounded-full border ${DOT[state]}`} />}{note}</span></button>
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
      {a.unresolved.length > 0 && <Panel title="Something is missing"><div className="p-4 text-sm flex flex-wrap items-center gap-3"><span className="flex-1 min-w-64">Missing: {a.unresolved.join(', ')}. {a.unresolved.some((x) => x.startsWith('Copybook')) ? 'Add the files under their own names; that makes a new version of the source.' : 'One program runs at a time here, so a called program has to become part of this source, or the call has to be left out for the test. Change the source below; the version before is kept.'}</span>
        {a.unresolved.some((x) => x.startsWith('Copybook')) && <label className={`${buttonClass('secondary')} focus-within:outline-2 ${busy ? 'opacity-40' : 'cursor-pointer'}`}>{busy === 'add' ? 'Adding…' : 'Add copybooks'}<input type="file" multiple accept=".cpy,.cbl,.cob,.txt" className="sr-only" disabled={!!busy} onChange={(e) => { const files = Array.from(e.target.files ?? []); e.target.value = ''; if (files.length) act('add', async () => { const books = Object.fromEntries(p.files.slice(1).map((f) => [f.file_name, f.content])); for (const f of files) books[f.name] = await f.text(); await post(p.project_id, '/source', { source: p.files[0].content, copybooks: books, reason: `Added ${files.map((f) => f.name).join(', ')}`, actor: who }) }) }} /></label>}</div></Panel>}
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
