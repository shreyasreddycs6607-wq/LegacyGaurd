import { useState } from 'react'
import { useNavigate } from 'react-router'
import { call } from '../api'
import { DECISIONS } from '../knowledge/Policies'
import { readState } from '../knowledge/state'
import type { State } from '../knowledge/types'
import { Button, Chip, Empty, ErrorPanel, Panel, SkeletonRows } from '../ui'
import { get, listProjects, post, type Conversion, type ParityResults, type Pipeline, type Project, type ProjectRow, type Rules } from './modernize/client'
import { hasMoved } from './modernize/stages'
import { FIELD, diffPlace, dots, Reviewer, savedName, useAct, useLoad } from './modernize/parts'

export const KINDS = { rule: 'Rule to approve', unclear: 'Open question', missing: 'Missing file or feature', failure: 'Failed tests', repair: 'Proposed code', policy: 'Policy differs', final: 'Final decision' } as const
type Kind = keyof typeof KINDS
type Item = { key: string; kind: Kind; title: string; why: string; impact: string; evidence: string; suggestion: string; tab: string; rule?: string; version?: number; check?: string }
type Facts = { p: Project; run: Pipeline; rules: Rules; versions: Conversion[]; parity: ParityResults; know: State | null }

const cut = (p: Project, name: string, from: number, to: number) => p.files.find((f) => f.file_name === name)?.content.split('\n').slice(from - 1, Math.min(to, from + 14)).map((l, i) => `${String(from + i).padStart(4)}  ${l}`).join('\n') ?? ''

/** Everything in one project that only a person can settle. Each entry is made from stored results, never guessed. */
export function toReview({ p, run, rules, versions, parity, know }: Facts): Item[] {
  const a = p.analysis, out: Item[] = []
  for (const x of a.unresolved) out.push({ key: `missing ${x}`, kind: 'missing', title: `${x}: missing`, why: 'LegacyGuard cannot guess what the missing part does.', impact: 'The program cannot be compiled, tested or converted without it.', evidence: '', suggestion: 'Get it from the team that runs the program and add it to the source.', tab: 'source' })
  for (const x of a.unsupported) out.push({ key: `cannot ${x}`, kind: 'missing', title: `The program uses ${x}`, why: 'It cannot run here, so nothing about it can be checked by running it.', impact: 'No conversion of this project can be verified here.', evidence: '', suggestion: 'Test it where the feature exists, or split off the part that does not need it.', tab: 'source' })
  for (const r of rules.rules.filter((x) => x.review_status === 'pending' || x.review_status === 'needs_clarification')) {
    const more = know?.rules.find((k) => k.rule_id === r.rule_id), at = r.source_refs[0], question = r.review_status === 'needs_clarification'
    out.push({ key: r.rule_id, kind: question ? 'unclear' : 'rule', rule: r.rule_id, title: r.title, why: question ? `${r.reviewer_id ?? 'An engineer'} has a question about it.` : more?.reasons.length ? `It needs a close look: ${more.reasons.join(', ').toLowerCase()}.` : 'It was read from the code. Nobody has said yet whether the business means it.',
      impact: `The new code has to follow it: ${[r.condition && `when ${r.condition}`, r.action || r.description].filter(Boolean).join(', ')}${r.else_action ? `; otherwise ${r.else_action}` : ''}`, evidence: at ? cut(p, at.file_name, at.start_line, at.end_line) : '', suggestion: 'Compare the rule with these lines. Approve it if they say the same and the business still wants it. Correct it if not.', tab: `rules?rule=${encodeURIComponent(r.rule_id)}` })
  }
  for (const c of know?.policy_checks ?? []) if (!c.decision && (c.status === 'POLICY_CONFLICT' || c.status === 'PROPOSED_POLICY_CHANGE')) out.push({ key: c.check_id, kind: 'policy', check: c.check_id, title: `${c.label}: the code says ${c.code_value}, the policy says ${c.policy_value}`, why: `${c.document} (version ${c.policy_version}, ${c.policy_status}) and the program do not agree. The document cannot say which one is meant.`, impact: c.rule_ids.length ? `It changes the outcome of ${c.rule_ids.join(', ')}.` : 'No rule uses this limit yet.', evidence: c.code_ref ? cut(p, c.code_ref.file_id, c.code_ref.start_line, c.code_ref.end_line) : '', suggestion: 'Keep what the program does during the conversion, and record a wanted change for later.', tab: 'policies' })
  for (const c of versions.filter((v) => v.state === 'proposed')) out.push({ key: `v${c.version}`, kind: 'repair', version: c.version, title: `Version ${c.version} is a proposal`, why: 'Code from a model replaces nothing until a person accepts it.', impact: c.parent_version ? `It would replace version ${c.parent_version}.` : 'It would become the current code.', evidence: [...c.notes, ...c.warnings].join('\n'), suggestion: 'Test the version first, then accept or refuse it.', tab: 'code' })
  const r = parity.result, bad = r && !r.stale.length ? r.tests.filter((t) => t.comparison_status !== 'passed') : []
  if (bad.length) { const d = bad[0].differences[0]; out.push({ key: 'failures', kind: 'failure', title: `${bad.length} of ${r!.metrics.total} tests do not match`, why: 'Both programs ran and did not agree. Somebody has to decide whether the code is corrected or the difference is wanted.', impact: `Version ${r!.basis.conversion} does not behave like the original on these inputs, so it cannot be approved.`, evidence: d ? `${bad[0].test_id}, ${diffPlace(d)}\nOriginal:       ${dots(d.expected)}\nConverted code: ${dots(d.actual)}` : bad[0].python_execution.stderr.slice(0, 600), suggestion: 'Look at the likely cause, then ask for a corrected version.', tab: 'failures' }) }
  if (run.status === 'waiting' && !hasMoved(run) && run.current_stage === 'approval') out.push({ key: 'final', kind: 'final', title: 'The project waits for its final decision', why: 'Only an engineer can approve the result.', impact: 'The report is written after the decision.', evidence: '', suggestion: 'Read the open points and decide.', tab: 'approval' })
  return out
}

async function load(id: string): Promise<Facts> {
  const [p, run, rules, versions, parity] = await Promise.all([get<Project>(id), get<Pipeline>(id, '/pipeline/status'), get<Rules>(id, '/rules'), get<{ conversions: Conversion[] }>(id, '/conversions').then((r) => r.conversions), get<ParityResults>(id, '/parity/results')])
  return { p, run, rules, versions, parity, know: rules.knowledge_project ? await readState(rules.knowledge_project) : null }
}

const PAGE = 5
/** One place for everything that waits for a mainframe engineer, over all projects. */
export default function Reviews() {
  const list = useLoad(listProjects, 0)
  const [who, setWho] = useState(savedName)
  const [kind, setKind] = useState<Kind | ''>('')
  const [project, setProject] = useState('')
  const [most, setMost] = useState(PAGE)
  const rows = (list.data?.projects ?? []).filter((p) => !project || p.project_id === project)
  return (
    <div className="px-4 lg:px-8 py-7 space-y-5 max-w-[1320px]">
      <header className="flex flex-wrap items-end gap-4"><div className="flex-1 min-w-72"><h1 className="text-3xl leading-tight">Review queue</h1><p className="text-muted mt-1 max-w-2xl">What the tool must not decide by itself. Every decision is kept in the project's history with your name.</p></div>
        <Reviewer who={who} setWho={setWho} /></header>
      <div className="flex flex-wrap gap-4 text-sm"><label className="flex items-center gap-2">Project<select className={FIELD} value={project} onChange={(e) => setProject(e.target.value)}><option value="">All</option>{list.data?.projects.map((p) => <option key={p.project_id} value={p.project_id}>{p.name} ({p.project_id})</option>)}</select></label>
        <label className="flex items-center gap-2">Kind<select className={FIELD} value={kind} onChange={(e) => setKind(e.target.value as Kind | '')}><option value="">All</option>{Object.entries(KINDS).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label></div>
      <ErrorPanel error={list.err} onRetry={list.reload} />
      {!list.data ? !list.err && <SkeletonRows /> : !rows.length ? <Panel><Empty>There are no projects yet, so nothing waits for a review.</Empty></Panel> : rows.slice(0, most).map((r) => <OneProject key={r.project_id} row={r} who={who.trim()} kind={kind} />)}
      {rows.length > most && <Button variant="secondary" onClick={() => setMost(most + PAGE)}>Show more projects ({rows.length - most} left)</Button>}
    </div>
  )
}

const FEW = 6
function OneProject({ row, who, kind }: { row: ProjectRow; who: string; kind: Kind | '' }) {
  const id = row.project_id, go = useNavigate()
  const { data, err, reload } = useLoad(() => load(id), 0)
  const { busy, err: actErr, act } = useAct(reload)
  const [all, setAll] = useState(false)
  if (!data) return <Panel title={row.name}>{err ? <div className="p-4"><ErrorPanel error={err} onRetry={reload} /></div> : <SkeletonRows rows={2} />}</Panel>
  const items = toReview(data).filter((x) => !kind || x.kind === kind), open = (tab: string) => go(`/modernize/${id}/${tab}`)
  return (
    <Panel title={<>{row.name} <span className="text-sm font-normal text-muted">{items.length ? `${items.length} open` : 'nothing open'}</span></>} actions={<Button variant="secondary" onClick={() => go(`/modernize/${id}`)}>Open project</Button>}>
      {actErr != null && <div className="p-3"><ErrorPanel error={actErr} /></div>}
      {data.p.busy && <p className="px-4 py-2 text-sm text-accent">The pipeline is running. Decisions are possible again when it stops.</p>}
      <ul>{(all ? items : items.slice(0, FEW)).map((x) => <Entry key={x.key} x={x} who={who} busy={!!busy || data.p.busy} editable={data.rules.editable} open={open}
        review={(status, comment) => act(x.key, () => post(id, `/rules/${x.rule}/review`, { status, comment, actor: who }))}
        accept={(accept) => act(x.key, () => post(id, `/conversions/${x.version}/decision`, { accept, actor: who }))}
        policy={(decision, reason) => act(x.key, () => call('POST', `/api/projects/${encodeURIComponent(data.know!.project_id)}/policies/decide`, { source_revision: data.know!.source_revision, reviewer_id: who, check_id: x.check, decision, reason }))} />)}</ul>
      {items.length > FEW && !all && <div className="p-3"><Button variant="secondary" onClick={() => setAll(true)}>Show all {items.length}</Button></div>}
    </Panel>
  )
}

function Entry({ x, who, busy, editable, open, review, accept, policy }: { x: Item; who: string; busy: boolean; editable: boolean; open: (tab: string) => void; review: (s: string, comment: string) => void; accept: (yes: boolean) => void; policy: (d: string, reason: string) => void }) {
  const [note, setNote] = useState('')
  const off = busy || !who, title = who ? '' : 'Enter your name at the top first'
  const say = x.rule || x.check
  return (
    <li className="px-4 py-3 border-b last:border-0 border-line text-sm"><details>
      <summary className="flex flex-wrap items-center gap-3"><Chip tone={x.kind === 'failure' || x.kind === 'missing' ? 'fail' : 'warn'}>{KINDS[x.kind]}</Chip><b className="flex-1 min-w-60">{x.title}</b>{x.rule && <span className="font-mono text-muted">{x.rule}</span>}</summary>
      <div className="pt-3 grid lg:grid-cols-2 gap-x-8 gap-y-3">
        <dl className="space-y-2"><div><dt className="text-muted">Why a person is needed</dt><dd>{x.why}</dd></div><div><dt className="text-muted">What it affects</dt><dd className="whitespace-pre-line">{x.impact}</dd></div><div><dt className="text-muted">Suggested next step</dt><dd>{x.suggestion}</dd></div></dl>
        {x.evidence && <div className="min-w-0"><p className="text-muted">Evidence</p><pre tabIndex={0} className="font-mono text-[13px] leading-5 bg-elevated rounded-md p-3 overflow-auto max-h-64 whitespace-pre">{x.evidence}</pre></div>}
        <div className="lg:col-span-2 flex flex-wrap items-end gap-2">
          {say && <label className="w-full max-w-xl"><span className="block text-muted mb-1">{x.check ? 'Reason (needed)' : 'Comment (optional)'}</span><input className={`${FIELD} w-full`} value={note} onChange={(e) => setNote(e.target.value)} /></label>}
          {x.rule && editable && <><Button variant="pass" disabled={off} title={title} onClick={() => review('approved', note)}>Approve</Button><Button variant="secondary" onClick={() => open(x.tab)}>Correct</Button><Button variant="danger" disabled={off} title={title} onClick={() => review('rejected', note)}>Reject</Button>{x.kind !== 'unclear' && <Button variant="secondary" disabled={off} title={title} onClick={() => review('needs_clarification', note)}>Request clarification</Button>}</>}
          {x.check && Object.entries(DECISIONS).map(([k, l]) => <Button key={k} variant="secondary" disabled={off || !note.trim()} title={title || (note.trim() ? '' : 'Give a reason first')} onClick={() => policy(k, note)}>{l}</Button>)}
          {x.version && <><Button variant="secondary" onClick={() => open(x.tab)}>See and test the code</Button><Button variant="pass" disabled={off} title={title} onClick={() => accept(true)}>Approve</Button><Button variant="danger" disabled={off} title={title} onClick={() => accept(false)}>Reject</Button></>}
          {!x.version && !(x.rule && editable) && <Button variant="secondary" onClick={() => open(x.tab)}>{x.kind === 'failure' ? 'Find the cause' : x.kind === 'final' ? 'Go to the decision' : 'Open'}</Button>}
        </div></div>
    </details></li>
  )
}
