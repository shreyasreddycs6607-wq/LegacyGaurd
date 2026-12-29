// The tabs where something is made: the pipeline, the rules, the code and the tests.
import { Link, useNavigate, useSearchParams } from 'react-router'
import { Fragment, useState } from 'react'
import { api } from '../../api'
import { knowledgeProject } from '../../saved'
import { useStore } from '../../store'
import { Button, Chip, Empty, ErrorPanel, Panel, SkeletonRows } from '../../ui'
import { get, post, type Conversion, type Pipeline, type Project, type Rule, type Rules, type Test, type Tests } from './client'
import { AREA, Code, DiffText, FIELD, Stale, Status, day, useAct, useLoad, words } from './parts'

export type TabProps = { p: Project; who: string; tick: number; changed: () => void; open: (tab: string) => void }

/** What the button that moves the pipeline says and does. */
export function nextMove(run: Pipeline): { label: string; from?: string; waits?: string } {
  const at = run.stages.find((s) => s.id === run.current_stage)
  if (!run.pipeline_run_id) return { label: 'Start the pipeline' }
  if (run.status === 'waiting' && at) return { label: 'Go on', waits: at.detail }
  if (run.status === 'failed' && at) return { label: `Try "${at.title}" again`, from: at.id }
  return { label: run.status === 'completed' ? 'Run it again' : 'Go on' }
}

const lines = (r: Rule) => r.source_refs.map((s) => `${s.file_name} ${s.start_line}-${s.end_line}`).join(', ')
const list = (v: string) => v.split(',').map((x) => x.trim()).filter(Boolean)

function RuleForm({ rule, extracted, busy, onSave, onClose }: { rule: Rule | null; extracted: boolean; busy: boolean; onSave: (body: object) => void; onClose: () => void }) {
  const ref = rule?.source_refs[0]
  const [f, setF] = useState({ title: rule?.title ?? '', condition: rule?.condition ?? '', action: rule?.action ?? '', else_action: rule?.else_action ?? '', description: rule?.description ?? '', inputs: rule?.inputs.join(', ') ?? '', outputs: rule?.outputs.join(', ') ?? '', from: `${ref?.start_line ?? ''}`, to: `${ref?.end_line ?? ''}` })
  const field = (k: keyof typeof f, label: string, wide = false) => <label className={`text-sm ${wide ? 'md:col-span-2' : ''}`}><span className="block text-muted mb-1">{label}</span><input className={`${FIELD} w-full`} value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} /></label>
  return (
    <form className="p-4 grid md:grid-cols-2 gap-3" onSubmit={(e) => { e.preventDefault(); onSave({ ...(rule && { rule_id: rule.rule_id }), title: f.title, condition: f.condition, action: f.action, else_action: f.else_action, description: f.description, inputs: list(f.inputs), outputs: list(f.outputs), source_refs: [{ ...(ref && { file_name: ref.file_name }), start_line: +f.from, end_line: +f.to }] }) }}>
      {field('title', 'Rule in one line', true)}{field('condition', 'When')}{field('action', 'Then')}{field('else_action', 'Otherwise')}{field('description', 'More about it')}{!extracted && <>{field('inputs', 'Reads (fields, divided by commas)')}{field('outputs', 'Changes (fields, divided by commas)')}</>}{!(extracted && rule) && <>{field('from', 'First COBOL line')}{field('to', 'Last COBOL line')}</>}
      <div className="md:col-span-2 flex gap-2"><button className="h-9 px-4 rounded-md bg-accent text-surface text-sm font-semibold disabled:opacity-40" disabled={busy || !f.title.trim() || !+f.from || !+f.to}>Save as pending</button><Button variant="secondary" onClick={onClose}>Close</Button></div>
    </form>
  )
}

export function RulesTab({ p, who, tick, changed }: TabProps) {
  const { data, err, reload } = useLoad(() => get<Rules>(p.project_id, '/rules'), tick)
  const { busy, err: actErr, act } = useAct(() => { reload(); changed() })
  const [edit, setEdit] = useState<Rule | 'new' | null>(null)
  const [q] = useSearchParams()
  const [shown, setShown] = useState(q.get('rule') ?? '')
  const [only, setOnly] = useState('')
  if (!data) return err ? <ErrorPanel error={err} onRetry={reload} /> : <SkeletonRows />
  const review = (r: Rule, status: string) => act(r.rule_id, () => post(p.project_id, `/rules/${r.rule_id}/review`, { status, actor: who }))
  return (
    <div className="space-y-4">
      <ErrorPanel error={actErr ?? err} />
      {data.warnings.map((w) => <p key={w} className="text-sm text-warn border border-warn-border bg-warn-bg rounded-md px-4 py-2.5">{w}</p>)}
      <Panel title={<>Business rules <Chip tone="neutral">{data.origin}</Chip></>} actions={<>{data.knowledge_project && <Link className="text-sm text-accent underline" to="/knowledge/review" onClick={() => knowledgeProject.set(data.knowledge_project!)}>Open {data.knowledge_project} in Knowledge</Link>}{data.editable && <Button variant="secondary" onClick={() => setEdit('new')}>Write a rule</Button>}</>}>
        {edit === 'new' && <div className="border-b border-line"><RuleForm rule={null} extracted={!!data.knowledge_project} busy={!!busy} onClose={() => setEdit(null)} onSave={(b) => act('new', () => post(p.project_id, '/rules', { ...b, actor: who })).then((ok) => ok && setEdit(null))} /></div>}
        {!data.rules.length && <Empty>No rules yet. Start the pipeline to find them. Without rules the conversion uses the COBOL source only.</Empty>}
        {data.rules.length > 0 && <>
          <div className="px-4 py-2.5 border-b border-line flex flex-wrap items-center gap-3 text-sm"><label className="flex items-center gap-2">Show<select className={FIELD} value={only} onChange={(e) => setOnly(e.target.value)}><option value="">All {data.rules.length}</option>{(['pending', 'needs_clarification', 'approved', 'rejected'] as const).map((k) => { const n = data.rules.filter((r) => r.review_status === k).length; return n > 0 && <option key={k} value={k}>{k === 'pending' ? 'Not reviewed' : words(k)} ({n})</option> })}</select></label><span className="text-muted">{data.rules.filter((r) => r.review_status === 'approved' || r.review_status === 'rejected').length} of {data.rules.length} decided</span>{data.editable && !who && <span className="text-warn font-medium">Enter your name at the top to decide.</span>}</div>
          <table className="data"><thead><tr><th>Rule</th><th>When</th><th>Then</th><th>Source</th><th>Review</th><th>Decision</th></tr></thead><tbody>{data.rules.filter((r) => !only || r.review_status === only).map((r) => { const opened = shown === r.rule_id; return <Fragment key={r.rule_id}>
            <tr className={opened ? 'bg-tint' : ''}><td className="min-w-44"><button className="text-left text-accent underline font-semibold" aria-expanded={opened} onClick={() => { setShown(opened ? '' : r.rule_id); setEdit(null) }}>{r.title}</button><span className="block font-mono text-xs text-muted">{r.rule_id} v{r.version}</span></td>
              <td className="font-mono">{r.condition || 'always'}</td><td className="whitespace-pre-line min-w-44">{r.action || r.description}</td><td className="font-mono whitespace-nowrap">{lines(r)}</td>
              <td><Status of={r.review_status} text={r.review_status === 'pending' ? 'Not reviewed' : undefined} />{r.reviewer_id && <span className="block text-muted">{r.reviewer_id}{r.reviewed_at && `, ${day(r.reviewed_at)}`}</span>}</td>
              <td>{data.editable && <div className="flex gap-2">{r.review_status !== 'approved' && <Button variant="pass" disabled={!!busy || !who} title={who ? '' : 'Enter your name at the top first'} onClick={() => review(r, 'approved')}>Approve</Button>}{r.review_status !== 'rejected' && <Button variant="danger" disabled={!!busy || !who} onClick={() => review(r, 'rejected')}>Reject</Button>}</div>}</td></tr>
            {opened && <tr><td colSpan={6} className="!p-0 bg-surface"><div className="p-4 space-y-3 text-sm">
              <dl className="grid grid-cols-[7rem_1fr] gap-x-3 gap-y-1">{r.else_action && <><dt className="text-muted">Otherwise</dt><dd className="whitespace-pre-line">{r.else_action}</dd></>}{r.description && <><dt className="text-muted">More about it</dt><dd className="whitespace-pre-line">{r.description}</dd></>}<dt className="text-muted">Reads</dt><dd className="font-mono">{r.inputs.join(', ') || '-'}</dd><dt className="text-muted">Changes</dt><dd className="font-mono">{r.outputs.join(', ') || '-'}</dd><dt className="text-muted">Evidence</dt><dd>{words(r.evidence_status || 'not stated')}</dd></dl>
              {r.source_refs.map((at) => { const f = p.files.find((x) => x.file_name === at.file_name); return f && <pre key={at.start_line} tabIndex={0} aria-label={`${at.file_name}, line ${at.start_line}`} className="font-mono text-[13px] leading-5 bg-elevated rounded-md p-3 overflow-auto max-h-72">{f.content.split('\n').slice(at.start_line - 1, at.end_line).map((l, i) => `${String(at.start_line + i).padStart(4)}  ${l}`).join('\n')}</pre> })}
              {data.editable && <div className="flex flex-wrap gap-2">{r.review_status !== 'needs_clarification' && <Button variant="secondary" disabled={!!busy || !who} onClick={() => review(r, 'needs_clarification')}>I have a question</Button>}<Button variant="secondary" onClick={() => setEdit(edit === r ? null : r)}>{edit === r ? 'Close the form' : 'Correct it'}</Button></div>}
            </div>{edit !== 'new' && edit?.rule_id === r.rule_id && <div className="border-t border-line bg-elevated/40"><RuleForm rule={r} extracted={!!data.knowledge_project} busy={!!busy} onClose={() => setEdit(null)} onSave={(b) => act('save', () => post(p.project_id, '/rules', { ...b, actor: who })).then((ok) => ok && setEdit(null))} /></div>}</td></tr>}
          </Fragment> })}</tbody></table></>}
      </Panel>
      <details className="bg-surface border border-rule rounded-lg"><summary className="px-4 py-3 font-semibold">All rules marked in {p.files[0].file_name}</summary><Code text={p.files[0].content} label="COBOL source" tone="bg-tint" mark={(n) => data.rules.some((r) => r.review_status !== 'rejected' && r.source_refs.some((s) => s.file_name === p.files[0].file_name && s.start_line <= n && n <= s.end_line))} /></details>
    </div>
  )
}

export const ORIGIN: Record<Conversion['origin'], string> = { generated: 'Written by the AI model', regenerated: 'Corrected by the AI model', engineer: 'Written by a person', reference: 'Bundled reference, written by hand', planted_bug: 'Testing fixture with a planted mistake' }

export function CodeTab({ p, who, tick, changed, ownCode }: TabProps & { ownCode: boolean }) {
  const { data, err, reload } = useLoad(() => get<{ conversions: Conversion[] }>(p.project_id, '/conversions').then((r) => r.conversions), tick)
  const [pick, setPick] = useState<number | null>(null)
  const { busy, err: actErr, act } = useAct(() => { reload(); changed(); setPick(null) })
  const [against, setAgainst] = useState<number | null>(null)
  const [mine, setMine] = useState<string | null>(null)
  const c = data?.find((x) => x.version === pick) ?? data?.[0]
  const base = against ?? c?.parent_version ?? null
  const diff = useLoad(() => (c && base ? get<{ diff: string }>(p.project_id, `/conversions/${c.version}/changes?against=${base}`) : Promise.resolve({ diff: '' })), `${c?.version}/${base}`)
  if (!data) return err ? <ErrorPanel error={err} onRetry={reload} /> : <SkeletonRows />
  const make = (name: string, body: object) => act(name, () => post(p.project_id, '/convert', { actor: who, ...body }))
  return (
    <div className="space-y-4">
      <ErrorPanel error={actErr ?? err} />
      {p.conversion && <Stale what="The code is" changed={p.conversion.stale} />}
      <Panel title="Convert to Python" actions={<Button disabled={!!busy || p.kind === 'unsupported'} onClick={() => make('ai', {})}>{busy === 'ai' ? 'The AI model is writing…' : data.length ? 'Convert code again' : 'Convert code'}</Button>}>
        {busy === 'ai' && <progress className="block w-full h-1.5 accent-accent" aria-label="The AI model is writing" />}
        <div className="px-4 py-3 text-sm space-y-2">
          <p className="text-muted">{p.kind === 'unsupported' ? `This program uses ${p.analysis.unsupported.join(', ') || 'something GnuCOBOL does not have'}, so its conversion could not be checked here.` : 'The AI model gets the source and the approved rules, and writes one version. Earlier versions are kept.'}</p>
          <details open={mine != null}><summary className="font-semibold">Configuration and other ways</summary><div className="pt-3 space-y-3">
            <OtherLanguage p={p} />
            {ownCode && c && <p><Button variant="secondary" disabled={!!busy} onClick={() => setMine(mine == null ? c.generated_files[0].content : null)}>{mine == null ? 'Change it by hand' : 'Close the editor'}</Button></p>}
            {p.example && <p className="flex flex-wrap items-center gap-2">Without an AI model:<Button variant="secondary" disabled={!!busy} onClick={() => make('ref', { bundled: 'reference' })}>Use the reference</Button><Button variant="secondary" disabled={!!busy} onClick={() => make('bug', { bundled: 'planted_bug' })}>Use the version with a planted mistake</Button></p>}
          </div></details>
        </div>
      </Panel>
      {mine != null && c && <Panel title={`New version from version ${c.version}`} actions={<Button disabled={!!busy || !mine.trim()} onClick={() => make('mine', { source: mine, parent_version: c.version }).then((ok) => ok && setMine(null))}>Save as a new version</Button>}><textarea wrap="off" rows={22} spellCheck={false} aria-label="Python code" className="w-full font-mono text-[13px] leading-5 p-3" value={mine} onChange={(e) => setMine(e.target.value)} /></Panel>}
      {!c ? <Panel><Empty>No converted code yet. Approve the rules first: the model gets the source with the approved rules.</Empty></Panel> : <>
        <Panel title="Versions"><table className="data"><thead><tr><th>Version</th><th>How it was made</th><th>State</th><th>Corrects</th><th>Made</th></tr></thead><tbody>
          {data.map((x) => <tr key={x.version} className={x === c ? 'bg-tint' : ''}><td><button className="text-accent underline font-semibold" aria-pressed={x === c} onClick={() => { setPick(x.version); setAgainst(null) }}>Version {x.version}</button></td><td>{ORIGIN[x.origin]}{x.instructions && <span className="block text-muted">{x.instructions}</span>}</td><td><Status of={x.state} text={x.state === 'proposed' ? 'Proposed, waits for you' : undefined} /></td><td>{x.parent_version ? `Version ${x.parent_version}` : '-'}</td><td className="whitespace-nowrap">{day(x.created_at)}</td></tr>)}
        </tbody></table></Panel>
        {c.origin === 'planted_bug' && <p className="text-sm font-semibold text-warn">{c.label}</p>}
        {c.state === 'proposed' && <Decide p={p} c={c} who={who} busy={!!busy} act={act} />}
        <div className="grid xl:grid-cols-2 gap-4 items-start">
          <Panel title={`Original, ${p.files[0].file_name}`}><Code text={p.files[0].content} label="Original" /></Panel>
          <Panel title={`Version ${c.version}, ${c.generated_files[0].file_name}`}><Code text={c.generated_files[0].content} label={`Version ${c.version}`} tone="bg-tint" mark={(n) => c.rule_mappings.some((m) => m.start_line <= n && n <= m.end_line)} /></Panel>
        </div>
        {c.rule_mappings.length > 0 && <p className="text-sm text-muted">Marked lines carry a rule: {c.rule_mappings.map((m) => `${m.rule_id} at ${m.start_line}-${m.end_line}`).join(', ')}. The links are comments in the code, checked against the parser.</p>}
        {data.length > 1 && <Panel title="What changed" actions={<label className="text-sm flex items-center gap-2">Compare with<select className={FIELD} value={base ?? ''} onChange={(e) => setAgainst(+e.target.value || null)}><option value="">Choose…</option>{data.filter((x) => x !== c).map((x) => <option key={x.version} value={x.version}>Version {x.version}</option>)}</select></label>}>{base ? diff.err ? <ErrorPanel error={diff.err} /> : <DiffText text={diff.data?.diff ?? ''} /> : <Empty>Choose the version to compare with.</Empty>}</Panel>}
        {(c.warnings.length > 0 || c.notes.length > 0) && <Panel title="Remarks"><ul className="px-4 py-3 text-sm space-y-1 list-disc pl-8">{c.warnings.map((w) => <li key={w} className="text-warn">{w}</li>)}{c.notes.map((n) => <li key={n}>{n} <span className="text-muted">(from the model)</span></li>)}</ul></Panel>}
      </>}
    </div>
  )
}

/** The stages check Python. Every other language goes to the Convert code tool, with this program already in it. */
function OtherLanguage({ p }: { p: Project }) {
  const { setHandover } = useStore(), go = useNavigate()
  const opt = useLoad(() => api.translateOptions(), 0)
  const { busy, err, act } = useAct(() => {})
  const [to, setTo] = useState('python')
  const move = () => act('go', async () => {
    const copybooks = Object.fromEntries(p.files.slice(1).map((f) => [f.file_name, f.content]))
    const what = await api.recognise(p.files[0].file_name, p.files[0].content, copybooks)
    setHandover({ name: p.files[0].file_name, source: p.files[0].content, copybooks, what, to }); go('/translate')
  })
  return <div className="space-y-2"><div className="flex flex-wrap items-center gap-3"><label className="flex items-center gap-2">Target language<select className={FIELD} value={to} onChange={(e) => setTo(e.target.value)}>{(opt.data?.languages ?? [{ id: 'python', name: 'Python', ready: true }]).filter((l) => l.id !== 'cobol').map((l) => <option key={l.id} value={l.id} disabled={!l.ready}>{l.name}{l.ready ? '' : ' (not installed here)'}</option>)}</select></label>
    {to !== 'python' && <Button variant="secondary" disabled={!!busy} onClick={move}>{busy ? 'Opening…' : 'Open in Convert code'}</Button>}</div>
    <p className="text-muted">{to === 'python' ? 'Rules, tests and the approval in this project follow the Python version.' : 'Convert code writes and checks this language on its own. Its result is not part of this project.'}</p><ErrorPanel error={err ?? opt.err} /></div>
}

/** Accept or refuse a proposed version. Its tests can run before the decision. */
export function Decide({ p, c, who, busy, act }: { p: Project; c: Conversion; who: string; busy: boolean; act: (n: string, go: () => Promise<unknown>) => Promise<boolean> }) {
  const say = (accept: boolean) => act('decide', () => post(p.project_id, `/conversions/${c.version}/decision`, { accept, actor: who }))
  return (
    <div className="border border-warn-border bg-warn-bg rounded-md px-4 py-3 flex flex-wrap items-center gap-3 text-sm">
      <span className="flex-1 min-w-64"><b>Version {c.version} is a proposal.</b> It replaces nothing until you accept it. Test it first.</span>
      <Button variant="secondary" disabled={busy} onClick={() => act('test', () => post(p.project_id, '/parity/run', { conversion_version: c.version, actor: who }))}>Test version {c.version}</Button>
      <Button variant="pass" disabled={busy || !who} title={who ? '' : 'Enter your name at the top first'} onClick={() => say(true)}>Accept</Button><Button variant="danger" disabled={busy || !who} onClick={() => say(false)}>Refuse</Button>
    </div>
  )
}

export function TestsTab({ p, who, tick, changed, ai }: TabProps & { ai: string }) {
  const { data, err, reload } = useLoad(() => get<Tests>(p.project_id, '/tests'), tick)
  const { busy, err: actErr, act } = useAct(() => { reload(); changed() })
  const [kind, setKind] = useState('')
  const [edit, setEdit] = useState<Test | 'new' | null>(null)
  if (!data) return err ? <ErrorPanel error={err} onRetry={reload} /> : <SkeletonRows />
  const shown = data.tests.filter((t) => !kind || t.category === kind)
  const make = (use_model: boolean) => act(use_model ? 'ai' : 'gen', () => post(p.project_id, '/tests/generate', { use_model, actor: who }))
  const set = (t: Test, review_status: string) => act(t.test_id, () => post(p.project_id, '/tests', { test_id: t.test_id, review_status, actor: who }))
  return (
    <div className="space-y-4">
      <ErrorPanel error={actErr ?? err} />
      <Stale what="The tests are" changed={data.stale} />
      <Panel title={`Tests${data.suite_version ? `, suite ${data.suite_version}` : ''}`} actions={<>
        {data.tests.length > 0 && <label className="text-sm flex items-center gap-2">Kind<select className={FIELD} value={kind} onChange={(e) => setKind(e.target.value)}><option value="">All {data.tests.length}</option>{[...new Set(data.tests.map((t) => t.category))].sort().map((c) => <option key={c}>{c}</option>)}</select></label>}
        <Button variant="secondary" onClick={() => setEdit('new')}>Write a test</Button>
        {p.kind === 'console' && <Button variant="secondary" disabled={!!busy} onClick={() => make(true)}>{busy === 'ai' ? 'Asking…' : `Ask ${ai} for more inputs`}</Button>}
        <Button disabled={!!busy || p.kind === 'unsupported'} onClick={() => make(false)}>{busy === 'gen' ? 'Working…' : 'Generate tests'}</Button></>}>
        {edit && <TestForm key={edit === 'new' ? 'new' : edit.test_id} test={edit === 'new' ? null : edit} busy={!!busy} canSave={!!who} onClose={() => setEdit(null)} onSave={(b) => act('save', () => post(p.project_id, '/tests', { ...b, actor: who })).then((ok) => ok && setEdit(null))} />}
        {!data.tests.length ? <Empty>No tests yet. Generate them: both sides of every condition, zero, negative, very large and wrong input.</Empty> : (
          <table className="data"><thead><tr><th>Test</th><th>What it is for</th><th>Kind</th><th>Input</th><th>Rules</th><th>From</th><th>Review</th><th /></tr></thead><tbody>
            {shown.map((t) => <tr key={t.test_id}><td className="font-mono">{t.test_id}</td><td className="min-w-48">{t.title}</td><td>{t.category}</td><td className="font-mono whitespace-pre max-w-60 overflow-hidden text-ellipsis">{t.stdin ? JSON.stringify(t.stdin.replace(/\n$/, '')).slice(1, -1).replace(/\\n/g, ' ⏎ ') || '(empty)' : t.input_files.map((f) => f.name).join(', ') || '(empty)'}</td><td className="font-mono">{t.business_rule_ids.join(', ') || '-'}</td><td>{t.created_by}</td>
              <td><Status of={t.review_status} quiet={t.review_status === 'pending'} text={t.review_status === 'pending' ? 'Not reviewed' : undefined} /></td>
              <td className="whitespace-nowrap space-x-3"><button className="text-accent underline" onClick={() => setEdit(t)}>Edit</button>{t.review_status !== 'approved' && <button className="text-pass underline disabled:opacity-40" disabled={!!busy || !who} onClick={() => set(t, 'approved')}>Approve</button>}{t.review_status !== 'rejected' && <button className="text-fail underline disabled:opacity-40" disabled={!!busy || !who} onClick={() => set(t, 'rejected')}>Leave out</button>}</td></tr>)}
          </tbody></table>)}
      </Panel>
      <p className="text-sm text-muted">Tests hold inputs only. The original program, run on GnuCOBOL, decides what the right output is.</p>
    </div>
  )
}

function TestForm({ test, busy, canSave, onSave, onClose }: { test: Test | null; busy: boolean; canSave: boolean; onSave: (body: object) => void; onClose: () => void }) {
  const [title, setTitle] = useState(test?.title ?? '')
  const [stdin, setStdin] = useState(test?.stdin ?? '')
  const [want, setWant] = useState(test?.expected_output ?? '')
  const [files, setFiles] = useState(test?.input_files ?? [])
  return (
    <form className="p-4 border-b border-line grid md:grid-cols-2 gap-3 text-sm" onSubmit={(e) => { e.preventDefault(); onSave({ ...(test && { test_id: test.test_id }), title, stdin, input_files: files, expected_output: want || null }) }}>
      <label className="md:col-span-2"><span className="block text-muted mb-1">What the test is for</span><input className={`${FIELD} w-full`} value={title} onChange={(e) => setTitle(e.target.value)} /></label>
      <label><span className="block text-muted mb-1">What is typed in, one value per line</span><textarea rows={4} className={`${AREA} font-mono`} value={stdin} onChange={(e) => setStdin(e.target.value)} /></label>
      <label><span className="block text-muted mb-1">What you expect (optional; shown beside the original's output, never used instead of it)</span><textarea rows={4} className={`${AREA} font-mono`} value={want} onChange={(e) => setWant(e.target.value)} /></label>
      {files.map((f, i) => <label key={f.name} className="md:col-span-2"><span className="block text-muted mb-1">File {f.name}</span><textarea wrap="off" rows={4} className={`${AREA} font-mono`} value={f.content} onChange={(e) => setFiles(files.map((x, j) => (j === i ? { ...x, content: e.target.value } : x)))} /></label>)}
      <div className="md:col-span-2 flex gap-2 items-center"><button className="h-9 px-4 rounded-md bg-accent text-surface text-sm font-semibold disabled:opacity-40" disabled={busy || !canSave || !title.trim()}>{test ? 'Save the test' : 'Add the test'}</button><Button variant="secondary" onClick={onClose}>Close</Button>{!canSave && <span className="text-warn">Enter your name at the top first.</span>}</div>
    </form>
  )
}
