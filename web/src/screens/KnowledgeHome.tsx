import { lazy, Suspense, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { USE_FIXTURES, call } from '../api'
import Ask from '../knowledge/Ask'
import { readState } from '../knowledge/state'
import type { Ref, State } from '../knowledge/types'
import '../knowledge/knowledge.css'
import { currentProject, knowledgeProject } from '../saved'
import { useStore } from '../store'
import { Button, Chip, Empty, ErrorPanel, Panel, SkeletonRows } from '../ui'
import { listProjects, listSamples } from './modernize/client'
import { Code, FIELD, savedName, useAct, useLoad, words } from './modernize/parts'

const Workspace = lazy(() => import('../knowledge/Knowledge'))
/** The tabs of the full workspace by name, so that each has an address of its own. */
export const WORK: Record<string, number> = { workspace: 0, dependencies: 1, 'business-model': 2, review: 3, 'knowledge-base': 4, search: 5, assistant: 6, policies: 7 }
const VIEWS = [['', 'Ask'], ['rules', 'Rule library'], ['documents', 'Documents and corrections'], ['glossary', 'Glossary'], ['workspace', 'Full workspace']] as const

/** What is known about a program, in one place: ask first, look things up second, and the full workspace behind it. */
export default function KnowledgeHome() {
  const { view = '' } = useParams(), { currentId } = useStore()
  const list = useLoad(() => Promise.all([listProjects(), listSamples()]), 0)
  const saved = knowledgeProject.use(), mine = currentProject.use()
  const projects = (list.data?.[0].projects ?? []).filter((p) => p.knowledge_project), samples = list.data?.[1] ?? []
  const id = saved || projects.find((p) => p.project_id === mine)?.knowledge_project || projects[0]?.knowledge_project || samples[0]?.project_id || ''
  const names = new Map([...projects].reverse().map((p) => [p.knowledge_project!, p.name]))
  if (USE_FIXTURES) return <p className="p-8">Knowledge needs the live API. Disable fixture mode to continue.</p>
  const bar = <nav aria-label="Knowledge" className="flex overflow-x-auto overflow-y-hidden [scrollbar-width:thin] border-b border-rule">{VIEWS.map(([k, l]) => { const here = k === view || (k === 'workspace' && view in WORK); return <Link key={k} to={`/knowledge${k && `/${k}`}`} aria-current={here ? 'page' : undefined} className={`px-3 py-2 text-sm whitespace-nowrap border-b-[3px] ${here ? 'border-accent text-accent font-semibold' : 'border-transparent text-muted hover:text-ink'}`}>{l}</Link> })}</nav>
  if (view in WORK) return <><div className="px-4 md:px-7 pt-5 max-w-[1500px] mx-auto">{bar}</div>{list.data || list.err ? <Suspense fallback={<SkeletonRows />}><Workspace key={`${currentId}${view}`} start={WORK[view]} record={id} /></Suspense> : <SkeletonRows />}</>
  return (
    <div className="px-4 lg:px-8 py-7 space-y-5 max-w-[1320px]">
      <header className="flex flex-wrap items-end gap-4"><div className="flex-1 min-w-72"><h1 className="text-3xl leading-tight">Knowledge</h1><p className="text-muted mt-1 max-w-2xl">Business rules, documents and corrections, each with the source lines behind it. Every program has its own; nothing is mixed.</p></div>
        <label className="text-sm"><span className="block text-muted mb-1">Program</span><select className={`${FIELD} w-72 max-w-full`} value={id} onChange={(e) => knowledgeProject.set(e.target.value)}>
          {id && !names.has(id) && !samples.some((s) => s.project_id === id) && <option value={id}>{id}</option>}
          <optgroup label="Projects">{[...names].map(([k, n]) => <option key={k} value={k}>{n} ({k})</option>)}</optgroup><optgroup label="Sample companies (made up)">{samples.map((s) => <option key={s.project_id} value={s.project_id}>{s.company}</option>)}</optgroup></select></label></header>
      {bar}
      <ErrorPanel error={list.err} onRetry={list.reload} />
      {id ? <One key={id} id={id} view={view} sample={samples.find((s) => s.project_id === id)?.domain} /> : !list.err && <SkeletonRows />}
    </div>
  )
}

function One({ id, view, sample }: { id: string; view: string; sample?: string }) {
  const { data, err, reload } = useLoad(async () => ({ state: await readState(id) }), 0)
  const make = useAct(reload), go = useNavigate()
  const [at, setAt] = useState<Ref | null>(null)
  if (!data) return err ? <ErrorPanel error={err} onRetry={reload} /> : <SkeletonRows />
  const s = data.state
  if (!s) return <Panel><Empty>{sample ? <>This sample company was not loaded on this server yet. Loading it runs the same analysis as an upload.<span className="block mt-3"><Button disabled={!!make.busy} onClick={() => make.act('load', () => call('POST', `/api/samples/${sample}/load`, { reviewer_id: savedName() || 'local' }))}>{make.busy ? 'Reading the programs…' : 'Load it'}</Button></span></> : <>Nothing is stored for {id} yet. Start Modernization on its project reads it, or analyse it in the <Link className="text-accent underline" to="/knowledge/workspace">full workspace</Link>.</>}<ErrorPanel error={make.err} /></Empty></Panel>
  const rule = (r: string) => go(`/knowledge/review?rule=${encodeURIComponent(r)}`)
  return (
    <div className="ki space-y-4">
      {sample && <p className="text-sm text-muted">This company and its policies are made up.</p>}
      {view === '' && <Ask s={s} onRule={rule} />}
      {view === 'rules' && <Library s={s} inspect={setAt} />}
      {view === 'documents' && <Documents s={s} inspect={setAt} />}
      {view === 'glossary' && <Glossary s={s} inspect={setAt} />}
      {!VIEWS.some(([k]) => k === view) && <Panel><Empty>There is no page called {view}. <Link className="text-accent underline" to="/knowledge">Back to Knowledge</Link></Empty></Panel>}
      {at && <Panel title={`${at.file_id}, line ${at.start_line} to ${at.end_line}`} actions={<Button variant="secondary" onClick={() => setAt(null)}>Close</Button>}><Code key={`${at.file_id}${at.start_line}`} text={s.files[at.file_id] ?? ''} label={at.file_id} mark={(n) => n >= at.start_line && n <= at.end_line} show={at.start_line} /></Panel>}
    </div>
  )
}

const TONE = { approved: 'pass', rejected: 'fail' } as Record<string, 'pass' | 'fail'>
const Where = ({ at, inspect }: { at: Ref; inspect: (r: Ref) => void }) => <button className="text-accent underline font-mono text-left" onClick={() => inspect(at)}>{at.file_id} {at.start_line}-{at.end_line}</button>
const STEP = 25

function Library({ s, inspect }: { s: State; inspect: (r: Ref) => void }) {
  const [text, setText] = useState(''), [status, setStatus] = useState(''), [file, setFile] = useState(''), [most, setMost] = useState(STEP)
  const files = [...new Set(s.rules.map((r) => r.source_refs[0].file_id))].sort()
  const rows = s.rules.filter((r) => (!status || r.review_status === status) && (!file || r.source_refs[0].file_id === file) && `${r.rule_id} ${r.title} ${r.description} ${r.condition} ${r.business_process}`.toLowerCase().includes(text.trim().toLowerCase()))
  return (
    <Panel title="Rule library" actions={<Link className="text-sm text-accent underline" to="/knowledge/review">Review with history</Link>}>
      <div className="px-4 py-3 border-b border-line flex flex-wrap gap-4 items-end text-sm"><label>Find<input type="search" value={text} onChange={(e) => setText(e.target.value)} placeholder="Word, field or rule number" /></label><label>Program<select value={file} onChange={(e) => setFile(e.target.value)}><option value="">All</option>{files.map((f) => <option key={f}>{f}</option>)}</select></label><label>Review<select value={status} onChange={(e) => setStatus(e.target.value)}><option value="">All</option>{['pending', 'needs_clarification', 'approved', 'rejected'].map((k) => <option key={k} value={k}>{k === 'pending' ? 'Not reviewed' : words(k)}</option>)}</select></label><span className="text-muted">{rows.length} of {s.rules.length} rules</span></div>
      {!rows.length ? <Empty>{s.rules.length ? 'No rule fits.' : 'No rules were found in this program.'}</Empty> : <table><thead><tr><th>Rule</th><th>What it says</th><th>Part of</th><th>Source</th><th>Tests</th><th>Review</th></tr></thead><tbody>{rows.slice(0, most).map((r) => <tr key={r.rule_id}><td className="font-mono">{r.rule_id}</td><td><b>{r.title}</b><span className="block text-muted">{r.description !== r.title && r.description}</span></td><td>{r.business_process}</td><td><Where at={r.source_refs[0]} inspect={inspect} /></td><td>{r.tests.length || 'none'}</td><td><Chip tone={TONE[r.review_status] ?? 'warn'}>{r.review_status === 'pending' ? 'Not reviewed' : words(r.review_status)}</Chip></td></tr>)}</tbody></table>}
      {rows.length > most && <div className="p-3"><Button variant="secondary" onClick={() => setMost(most + STEP)}>Show {Math.min(STEP, rows.length - most)} more</Button></div>}
    </Panel>
  )
}

function Documents({ s, inspect }: { s: State; inspect: (r: Ref) => void }) {
  const notes = s.rules.flatMap((r) => (r.notes ?? []).map((n) => ({ ...n, rule: r.rule_id })))
  return <><Panel title="Documents and engineer knowledge" actions={<Link className="text-sm text-accent underline" to="/knowledge/knowledge-base">Add or change an entry</Link>}>{!s.documents.length ? <Empty>No documents yet. Policies, terms, lessons and accepted corrections show up here.</Empty> : <table><thead><tr><th>Document</th><th>Kind</th><th>Text</th><th>Source</th><th>Review</th></tr></thead><tbody>{s.documents.map((d) => <tr key={d.id}><td className="font-semibold">{d.name ?? d.id}<span className="block text-muted font-normal">version {d.version}</span></td><td>{words(d.document_type)}</td><td className="max-w-xl"><details><summary>{d.policy?.title ?? d.content.split('\n').find((l) => l.trim())?.replace(/^#+ /, '').slice(0, 90)}</summary><pre className="font-mono mt-2">{d.content}</pre></details></td><td>{d.source_refs[0] && <Where at={d.source_refs[0]} inspect={inspect} />}</td><td><Chip tone={TONE[d.approval_status] ?? 'warn'}>{words(d.approval_status)}</Chip></td></tr>)}</tbody></table>}</Panel>
    <Panel title="What engineers wrote about the rules">{!notes.length ? <Empty>No comments or scenarios yet.</Empty> : <ul className="p-4 space-y-2 text-sm">{notes.map((n, i) => <li key={i}><span className="font-mono">{n.rule}</span> {n.text} <span className="text-muted">({n.kind}, {n.actor})</span></li>)}</ul>}</Panel></>
}

function Glossary({ s, inspect }: { s: State; inspect: (r: Ref) => void }) {
  const [text, setText] = useState(''), [most, setMost] = useState(STEP * 2)
  const terms = s.documents.filter((d) => d.document_type === 'terminology')
  const fields = s.static_analysis.nodes.filter((n) => n.kind === 'variable' && n.name.toLowerCase().includes(text.trim().toLowerCase()))
  return <><Panel title="Terms" actions={<Link className="text-sm text-accent underline" to="/knowledge/knowledge-base">Add a term</Link>}>{terms.length ? <ul className="p-4 text-sm space-y-2">{terms.map((t) => <li key={t.id} className="whitespace-pre-line">{t.content}</li>)}</ul> : <Empty>No terms were written down yet.</Empty>}</Panel>
    <Panel title="Fields of the program"><div className="px-4 py-3 border-b border-line flex items-end gap-4 text-sm"><label>Find<input type="search" value={text} onChange={(e) => setText(e.target.value)} placeholder="Part of a name" /></label><span className="text-muted">{fields.length} fields</span></div>{!fields.length ? <Empty>No field fits.</Empty> : <table><thead><tr><th>Field</th><th>Picture</th><th>Type</th><th>Start value</th><th>Source</th></tr></thead><tbody>{fields.slice(0, most).map((n) => <tr key={n.id}><td className="font-mono">{n.name}</td><td className="font-mono">{n.pic}</td><td>{n.data_type}</td><td className="font-mono">{n.value}</td><td>{n.source_refs[0] && <Where at={n.source_refs[0]} inspect={inspect} />}</td></tr>)}</tbody></table>}{fields.length > most && <div className="p-3"><Button variant="secondary" onClick={() => setMost(most + STEP * 2)}>Show more</Button></div>}</Panel></>
}
