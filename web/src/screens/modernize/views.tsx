// The parts of the five stages that put stored results together: overview, summary, results, coverage, strength, repairs, runtime.
import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { DOES } from '../../recognised'
import { useStore } from '../../store'
import { Button, Chip, Empty, ErrorPanel, Panel, SkeletonRows } from '../../ui'
import Explorer from '../../knowledge/Explorer'
import Workflow from '../../knowledge/Workflow'
import Policies from '../../knowledge/Policies'
import Ask from '../../knowledge/Ask'
import { WithState } from '../../knowledge/state'
import type { PolicyCheck, State } from '../../knowledge/types'
import { call } from '../../api'
import { ORIGIN, nextMove, type TabProps } from './build'
import { get, post, type Anomalies, type Conversion, type Diagnosis, type Execution, type Matrix, type ParityResults, type Pipeline, type Project } from './client'
import { Code, Stale, Status, day, diffPlace, dots, useAct, useLoad, words } from './parts'
import { HELP, STAGES, STATE_WORDS, armsRun, halted, hasMoved, stageStates, type StageState } from './stages'

const TONE: Record<StageState, 'pass' | 'fail' | 'warn' | 'neutral' | 'accent'> = { todo: 'neutral', running: 'accent', waiting: 'warn', failed: 'fail', stale: 'warn', started: 'neutral', done: 'pass' }

/** One button for the whole way. It starts the real pipeline, shows where it is, and says why it stands still. */
export function OverviewTab({ p, who, run, changed, open }: TabProps & { run: Pipeline | null }) {
  const { busy, err, act } = useAct(changed)
  if (!run) return <SkeletonRows rows={5} />
  const move = nextMove(run), running = run.status === 'running', states = stageStates(p, run)
  const at = run.stages.find((s) => s.id === run.current_stage), moved = hasMoved(run), stopped = halted(run) && !moved && at
  const help = HELP[run.current_stage ?? ''], done = run.stages.filter((s) => s.status === 'completed' || s.status === 'skipped').length
  const start = (from?: string) => act('start', () => post(p.project_id, '/pipeline/start', { actor: who, from_stage: from ?? null }))
  const label = !run.pipeline_run_id ? 'Start Modernization' : move.label === 'Go on' ? 'Continue' : move.label
  const missing = [...p.analysis.unsupported.map((x) => `It uses ${x}, which cannot run here.`), ...p.analysis.unresolved.map((x) => `${x}: missing.`)]
  return (
    <div className="space-y-4">
      <ErrorPanel error={err} />
      <section aria-label="Start Modernization" className="bg-surface border border-rule rounded-lg">
        <div className="px-5 py-4 flex flex-wrap gap-4 items-center">
          <div className="flex-1 min-w-64"><h2 className="text-xl font-semibold">{running ? `Working: ${at?.title ?? 'starting'}` : !run.pipeline_run_id ? 'Ready to start' : run.status === 'completed' ? 'Every step is done' : stopped ? run.status === 'waiting' ? 'An engineer is needed' : 'The run stopped' : moved ? 'Ready to go on' : 'Paused'}</h2>
            <p className="text-sm text-muted mt-0.5">{!run.pipeline_run_id ? 'One button runs the five stages below, one after the other. It stops when a person has to decide. The conversion asks the AI model and sends it the source.' : `${done} of ${run.stages.length} steps done.${moved ? ' Something was decided or changed since it stopped. Continue checks again and goes on.' : ''}`}</p></div>
          {running ? <Button variant="secondary" disabled={!!busy} onClick={() => act('stop', () => post(p.project_id, '/pipeline/cancel'))}>Stop after this step</Button> : <Button variant={stopped && help ? 'secondary' : 'primary'} disabled={!!busy} onClick={() => start(move.from)}>{busy === 'start' ? 'Starting…' : label}</Button>}
        </div>
        <progress aria-label="Steps done" className="block w-full h-1.5 accent-accent" max={run.stages.length} value={done} />
        {stopped && <div role="status" className={`px-5 py-3 border-t text-sm flex flex-wrap items-center gap-x-4 gap-y-2 ${run.status === 'waiting' ? 'bg-warn-bg border-warn-border' : 'bg-fail-bg border-fail-border'}`}>
          <div className="flex-1 min-w-64"><b>{help?.why ?? 'This step needs attention.'}</b><p className="whitespace-pre-wrap break-words">{at.detail}</p></div>{help && <Button onClick={() => open(help.tab)}>{help.label}</Button>}</div>}
        {!run.pipeline_run_id && missing.length > 0 && <div className="px-5 py-3 border-t border-warn-border bg-warn-bg text-sm flex flex-wrap items-center gap-3"><span className="flex-1"><b>Something is in the way.</b> {missing.join(' ')}</span><Button variant="secondary" onClick={() => open('source')}>Look at the source</Button></div>}
      </section>
      <ol className="bg-surface border border-rule rounded-lg divide-y divide-line" aria-live="polite">{STAGES.map((st, i) => { const steps = run.stages.filter((x) => st.steps.includes(x.id)), state = states[st.id]; return (
        <li key={st.id}><details open={state === 'running' || state === 'waiting' || state === 'failed'}>
          <summary className="px-5 py-3 flex flex-wrap items-center gap-x-4 gap-y-1"><span className="w-6 h-6 rounded-full border border-rule text-xs font-semibold grid place-items-center tnum" aria-hidden="true">{i + 1}</span><b className="w-40">{st.title}</b><span className="flex-1 min-w-52 text-sm text-muted">{st.does}</span><Chip tone={TONE[state]}>{STATE_WORDS[state]}</Chip><button className="text-accent underline text-sm" onClick={(e) => { e.preventDefault(); open(st.parts[0].tab) }}>Open</button></summary>
          <ul className="pb-2">{steps.map((x) => <li key={x.id} className="pl-15 pr-5 py-1.5 text-sm grid md:grid-cols-[15rem_9rem_1fr_auto] gap-x-4 gap-y-0.5"><span className={x.status === 'pending' ? 'text-muted' : ''}>{x.title}</span><span>{x.status === 'pending' ? <span className="text-muted">Not run</span> : <Status of={x.status} quiet={x.status === 'skipped'} />}</span><span className={`break-words min-w-0 ${x.status === 'failed' || x.status === 'blocked' ? 'text-fail' : 'text-muted'}`}>{x.detail}</span><span>{!running && run.pipeline_run_id && x.status !== 'pending' && !['created', 'uploaded'].includes(x.id) && <button className="text-accent underline" disabled={!!busy} aria-label={`Run again from ${x.title}`} onClick={() => start(x.id)}>Run from here</button>}</span></li>)}</ul>
        </details></li>) })}</ol>
      {run.log.length > 0 && <details className="text-sm"><summary className="font-semibold">Log of this run</summary><pre tabIndex={0} className="font-mono text-[13px] whitespace-pre-wrap mt-2 border border-line bg-surface rounded-md p-3 max-h-72 overflow-auto">{run.log.join('\n')}</pre></details>}
    </div>
  )
}

/** What the program is, in two or three sentences made from what the parser found. */
export function plain(p: Project) {
  const a = p.analysis, ins = a.files.filter((f) => /INPUT|I-O/.test(f.mode)).length, outs = a.files.filter((f) => /OUTPUT|I-O|EXTEND/.test(f.mode)).length, name = p.module ?? a.program_id
  const about = p.module && DOES[p.module] ? ` ${DOES[p.module]}.` : ''
  return `${name} is a COBOL ${p.kind === 'records' ? 'batch program that works with record files' : p.kind === 'console' ? 'program that reads typed input and prints its result' : 'program'}, ${a.lines} lines long.${about} It has ${a.paragraphs.length} paragraphs and makes ${a.branches.length} decisions${a.files.length ? `. It reads ${ins} file${ins === 1 ? '' : 's'} and writes ${outs}` : ''}.`
}

const FACTOR = (k: string) => k.replaceAll('_', ' ')
export function RiskAndDomain({ s }: { s: State }) {
  const r = s.risk_assessment, tone = r.level === 'high' ? 'fail' : r.level === 'medium' ? 'warn' : 'pass'
  return (
    <div className="grid lg:grid-cols-2 gap-4 items-start">
      <Panel title="Detected business domain"><div className="p-4 text-sm space-y-2"><p className="text-xl font-semibold">{s.domain.label}</p>{s.domain.label === 'Unknown' && <p>No domain stands out. An engineer who knows the program should say what it is for.</p>}{s.domain.warning && <p className="text-warn">{s.domain.warning}</p>}
        <details><summary className="text-muted">How it was found</summary><p className="pt-1.5">{s.domain.method === 'keyword heuristic' ? 'It counts words that are typical for a domain, such as “loan” or “payroll”. This is a rule of thumb, not a trained model, and it can be wrong.' : `Method: ${s.domain.method}, version ${s.domain.model_version}. It was trained on programs that engineers labelled.`}</p></details></div></Panel>
      <Panel title="Migration risk assessment"><div className="p-4 text-sm space-y-2"><p className="text-xl font-semibold flex items-center gap-3"><Chip tone={tone}>{words(r.level)} risk</Chip><span className="tnum">{r.score} of 100 points</span></p>
        <details><summary className="text-muted">What counts, and how far to trust it</summary><dl className="pt-2 space-y-1">{Object.entries(r.factors).map(([k, v]) => <div key={k} className="flex items-center gap-3"><dt className="w-44 first-letter:uppercase">{FACTOR(k)}</dt><dd className="flex-1 flex items-center gap-2"><meter min={0} max={30} value={v} className="flex-1" />{v}</dd></div>)}</dl><p className="text-muted pt-2">{r.explanation} The points are added up by fixed rules ({r.method}); no model learned them.</p></details></div></Panel>
    </div>
  )
}

export function SummaryTab({ p, tick, open }: TabProps) {
  const a = p.analysis, copies = a.dependencies.filter((d) => d.kind === 'copybook'), others = a.dependencies.filter((d) => d.kind !== 'copybook')
  const trouble = [...a.unsupported.map((x) => `It uses ${x}, which cannot run here.`), ...a.unresolved.map((x) => `${x}: missing.`), ...a.warnings]
  return (
    <div className="space-y-4">
      <Panel title="In short"><div className="p-4 space-y-3 text-[15px]"><p className="max-w-3xl">{plain(p)}</p>
        {trouble.length ? <ul className="text-warn font-medium list-disc pl-5">{trouble.map((t) => <li key={t}>{t}</li>)}</ul> : <p className="text-sm text-pass font-medium">Everything it needs is here.</p>}
        {a.unresolved.length > 0 && <Button variant="secondary" onClick={() => open('source')}>See what is missing</Button>}</div></Panel>
      <WithState id={p.project_id} source={p.files[0].content} tick={tick} open={open}>{(s) => <RiskAndDomain s={s} />}</WithState>
      <Panel title="What goes in and what comes out"><div className="p-4 text-sm space-y-3">
        {a.files.length ? <table className="data"><thead><tr><th>File</th><th>In the program</th><th>Kind</th><th>Used for</th></tr></thead><tbody>{a.files.map((f) => <tr key={f.key}><td className="font-mono">{f.key}</td><td className="font-mono">{f.fd}</td><td>{words(f.org.toLowerCase())}</td><td>{({ INPUT: 'Reading', OUTPUT: 'Writing', 'I-O': 'Reading and changing', EXTEND: 'Adding to the end' } as Record<string, string>)[f.mode] ?? f.mode}</td></tr>)}</tbody></table>
          : <p>{p.kind === 'console' ? 'It reads what is typed in and prints its result. No files.' : 'No files were found.'}</p>}
        <p>Copybooks: {copies.length ? copies.map((c) => c.name).join(', ') : 'none'}. Other programs: {others.length ? others.map((c) => c.name).join(', ') : 'none'}.</p></div></Panel>
      <details className="bg-surface border border-rule rounded-lg"><summary className="px-4 py-3 font-semibold">Paragraphs, conditions and fields</summary><div className="grid xl:grid-cols-3 gap-4 p-4 items-start">
        <Mini title={`${a.paragraphs.length} paragraphs`} head={['Name', 'Lines']} rows={a.paragraphs.map((x) => [x.name, `${x.start}-${x.end}`])} /><Mini title={`${a.branches.length} conditions`} head={['Line', 'Condition']} rows={a.branches.map((x) => [`${x.line}`, x.condition])} /><Mini title={`${a.fields.length} fields`} head={['Field', 'Picture', 'From']} rows={a.fields.map((x) => [x.name, x.pic ?? 'group', x.copybook ?? `line ${x.line}`])} />
      </div></details>
    </div>
  )
}
function Mini({ title, head, rows }: { title: string; head: string[]; rows: string[][] }) {
  return <Panel title={title}>{rows.length ? <div className="max-h-96 overflow-auto"><table className="data"><thead><tr>{head.map((h) => <th key={h}>{h}</th>)}</tr></thead><tbody>{rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j} className="font-mono">{c}</td>)}</tr>)}</tbody></table></div> : <Empty>None.</Empty>}</Panel>
}

const ruleOf = (open: (tab: string) => void) => (id: string) => open(`rules?rule=${encodeURIComponent(id)}`)
export function DependenciesTab({ p, tick, open }: TabProps) {
  return <WithState id={p.project_id} source={p.files[0].content} tick={tick} open={open}>{(s, inspect) => <Explorer s={s} inspect={inspect} review={ruleOf(open)} />}</WithState>
}
export function ProcessesTab({ p, tick, open }: TabProps) {
  return <WithState id={p.project_id} source={p.files[0].content} tick={tick} open={open}>{(s, inspect) => <>
    <Workflow s={s} inspect={inspect} review={ruleOf(open)} />
    <Panel title="Decision table">{!s.rules.length ? <Empty>No decisions were found in this program.</Empty> : <table className="data"><thead><tr><th>Rule</th><th>Only when</th><th>Question</th><th>Outcome</th><th>What happens</th><th>Source</th></tr></thead><tbody>{s.rules.flatMap((r) => (r.arms?.length ? r.arms : [{ label: 'always', action: r.action }]).map((arm, i, all) => <tr key={r.rule_id + i}>
      {i === 0 && <><td rowSpan={all.length}><button className="font-mono text-accent underline whitespace-nowrap" onClick={() => ruleOf(open)(r.rule_id)}>{r.rule_id}</button></td><td rowSpan={all.length} className="font-mono">{r.guards?.map((g) => `${g.condition}: ${g.arm}`).join('; ') || '-'}</td><td rowSpan={all.length} className="font-mono">{r.condition || r.title}</td></>}
      <td>{arm.label}</td><td className="font-mono whitespace-pre-wrap">{arm.action || 'Nothing is written down'}</td>{i === 0 && <td rowSpan={all.length}><button className="text-accent underline whitespace-nowrap" onClick={() => inspect(r.source_refs[0])}>Line {r.source_refs[0].start_line}</button></td>}</tr>))}</tbody></table>}</Panel>
  </>}</WithState>
}
export function PoliciesTab({ p, who, tick, changed, open }: TabProps) {
  const { err, act } = useAct(changed)
  const send = (s: State, path: string, body: object) => act(path, () => { if (!who) throw new Error('Enter your name at the top first.'); return call('POST', `/api/projects/${encodeURIComponent(s.project_id)}${path}`, { source_revision: s.source_revision, reviewer_id: who, ...body }) })
  return <><p className="text-sm text-muted mb-4 max-w-3xl">A policy document is compared with the limits in the code. A difference waits for a person; the program is never changed here.</p><ErrorPanel error={err} />
    <WithState id={p.project_id} source={p.files[0].content} tick={tick} open={open}>{(s, inspect) => <Policies s={s} sample={false} loadRevisions={() => {}} inspect={inspect} review={ruleOf(open)} add={async (f) => { const content = await f.text(); send(s, '/policies', { name: f.name, content }) }} decide={(c: PolicyCheck, decision, reason) => send(s, '/policies/decide', { check_id: c.check_id, decision, reason })} />}</WithState></>
}
export function AskTab({ p, tick, open }: TabProps) {
  return <WithState id={p.project_id} source={p.files[0].content} tick={tick} open={open}>{(s) => <Ask s={s} onRule={ruleOf(open)} />}</WithState>
}

/** Totals first, then only what went wrong. Everything here comes from runs of both programs. */
export function VerifyTab({ p, who, tick, changed, open }: TabProps) {
  const { data, err, reload } = useLoad(() => get<ParityResults>(p.project_id, '/parity/results'), tick)
  const { busy, err: actErr, act } = useAct(() => { reload(); changed() })
  if (!data) return err ? <ErrorPanel error={err} onRetry={reload} /> : <SkeletonRows />
  const r = data.result, bad = r?.tests.filter((t) => t.comparison_status !== 'passed') ?? [], m = r?.metrics
  const run = () => act('run', () => post(p.project_id, '/parity/run', { ...(r && { policy: r.policy }), again: true, actor: who }))
  return (
    <div className="space-y-4">
      <ErrorPanel error={actErr ?? err} />
      <Stale what="These results are" changed={r?.stale ?? []} />
      <Panel title="Does the new program behave like the old one?" actions={<>
        <Button variant={p.suite ? 'secondary' : 'primary'} disabled={!!busy || p.kind === 'unsupported'} onClick={() => act('gen', () => post(p.project_id, '/tests/generate', { use_model: false, actor: who }))}>{busy === 'gen' ? 'Working…' : p.suite ? 'Generate tests again' : 'Generate tests'}</Button>
        <Button variant={p.suite ? 'primary' : 'secondary'} disabled={!!busy || !p.conversion || !p.suite} title={!p.conversion ? 'Convert the code first' : !p.suite ? 'Generate tests first' : ''} onClick={run}>{busy === 'run' ? 'Running both programs…' : 'Run tests'}</Button></>}>
        {!r || !m ? <Empty>{!p.suite ? 'There are no tests yet. Generate them first; that needs no AI model.' : !p.conversion ? 'There is no converted code yet. Convert it first, then run the tests.' : `${p.suite.tests} tests are ready. Run them on both programs.`}</Empty> : <>
          <dl className="grid grid-cols-2 lg:grid-cols-4">{([['Tests', m.total, ''], ['Passed', m.passed, m.passed ? 'text-pass' : ''], ['Failed', m.failed + m.execution_errors, m.failed + m.execution_errors ? 'text-fail' : ''], ['Unverified', m.blocked + m.unsupported + m.inconclusive, '']] as const).map(([k, v, c]) => <div key={k} className="px-5 py-3 border-line border-b lg:border-b-0 lg:border-r last:border-0"><dt className="text-sm text-muted">{k}</dt><dd className={`text-3xl font-semibold tnum ${c}`}>{v}</dd></div>)}</dl>
          <p className="px-5 py-3 border-t border-line text-sm"><b className={m.all_match ? 'text-pass' : m.passed < m.total ? 'text-fail' : ''}>{m.all_match ? `All ${m.total} tests match.` : `${m.passed} of ${m.total} tests match.`}</b> Version {r.basis.conversion} of the code against the original on GnuCOBOL. Evidence within the tested inputs: it says nothing about others.</p>
          {r.errors.map((e) => <pre key={e.runtime} className="px-5 py-3 border-t border-line font-mono text-[13px] whitespace-pre-wrap text-fail">{e.runtime === 'cobol' ? 'Original' : 'Converted code'}: {words(e.status)}{'\n'}{e.text}</pre>)}
        </>}
      </Panel>
      {bad.length > 0 && <Panel title={`What went wrong${bad.length > 5 ? `, the first 5 of ${bad.length}` : ''}`} actions={<Button onClick={() => open('failures')}>Find the cause</Button>}>
        <table className="data"><thead><tr><th>Test</th><th>What it is for</th><th>Result</th><th>Where</th><th>Original</th><th>Converted code</th></tr></thead><tbody>{bad.slice(0, 5).map((t) => { const d = t.differences[0]; return <tr key={t.test_id}><td className="font-mono">{t.test_id}</td><td>{t.title}</td><td><Status of={t.comparison_status} text={t.comparison_status === 'failed' ? 'Differs' : undefined} /></td><td>{d ? diffPlace(d) : '-'}</td><td className="font-mono whitespace-pre-wrap text-pass">{d ? dots(d.expected) : ''}</td><td className="font-mono whitespace-pre-wrap text-fail">{d ? dots(d.actual) : ''}</td></tr> })}</tbody></table></Panel>}
      {m && m.untested_rules.length > 0 && <p className="text-sm text-warn font-medium">No test reaches {m.untested_rules.join(', ')}. Write a test for it under Test cases.</p>}
    </div>
  )
}

export function CoverageTab({ p, tick, open }: TabProps) {
  const { data, err, reload } = useLoad(() => Promise.all([get<ParityResults>(p.project_id, '/parity/results'), get<Matrix>(p.project_id, '/traceability')]), tick)
  if (!data) return err ? <ErrorPanel error={err} onRetry={reload} /> : <SkeletonRows />
  const r = data[0].result, hits = r?.tests.map((t) => t.lines_hit) ?? []
  if (!r) return <Panel><Empty>Coverage comes from running the original. Run the tests first. <button className="text-accent underline" onClick={() => open('verify')}>Go to Results</button></Empty></Panel>
  const c = armsRun(p.analysis.branches, hits)
  if (!c.lines.size) return <Panel><Empty>GnuCOBOL gave no line numbers for these runs, so coverage is not known.{p.module && ' The Test lab measures it for this program.'}</Empty></Panel>
  const word = { ran: ['Ran', 'pass'], missed: ['No test ran it', 'fail'], dead: ['Cannot happen', 'neutral'], unseen: ['Not measurable', 'neutral'] } as const
  return (
    <div className="space-y-4">
      <Stale what="Coverage is" changed={r.stale} />
      <Panel title="How much of the original the tests ran"><dl className="grid sm:grid-cols-3 text-sm"><div className="px-5 py-3"><dt className="text-muted">Outcomes of conditions that ran</dt><dd className={`text-2xl font-semibold tnum ${c.ran === c.of ? 'text-pass' : 'text-warn'}`}>{c.of ? `${c.ran} of ${c.of}` : 'no conditions'}</dd></div><div className="px-5 py-3"><dt className="text-muted">Lines that ran</dt><dd className="text-2xl font-semibold tnum">{c.lines.size}</dd></div><div className="px-5 py-3"><dt className="text-muted">Business rules a test reaches</dt><dd className="text-2xl font-semibold tnum">{r.metrics.rules ? `${r.metrics.rules_tested} of ${r.metrics.rules}` : 'no rules yet'}</dd></div></dl>
        <p className="px-5 py-3 border-t border-line text-sm text-muted">From the lines GnuCOBOL noted while the {r.metrics.total} tests ran. An outcome without a statement of its own leaves no trace and is not counted.</p></Panel>
      <Panel title="Conditions">{c.rows.length ? <table className="data"><thead><tr><th>Line</th><th>Condition</th><th>Outcomes</th></tr></thead><tbody>{c.rows.map((b) => <tr key={b.id}><td className="font-mono">{b.line}</td><td className="font-mono">{b.condition}</td><td><span className="flex flex-wrap gap-2">{b.arms.map((x) => <span key={x.id} title={x.dead}>{x.id.split('.').pop()} <Chip tone={word[x.state][1]}>{word[x.state][0]}</Chip></span>)}</span></td></tr>)}</tbody></table> : <Empty>The program has no conditions.</Empty>}</Panel>
      <Panel title={`Lines the tests ran, ${p.files[0].file_name}`}><Code text={p.files[0].content} label="Lines that ran" tone="bg-pass-bg" mark={(n) => c.lines.has(n)} /></Panel>
      {p.module && <LabLink module={p.module} to="/trace" text="The Test lab shows line and branch percentages for this program, measured with gcov on its own tests." label="Open coverage in the Test lab" />}
    </div>
  )
}

/** To the older screens that work on CardDemo programs, with the right program chosen. */
export function LabLink({ module, to, text, label }: { module: string; to: string; text: string; label: string }) {
  const s = useStore(), go = useNavigate()
  return <p className="text-sm flex flex-wrap items-center gap-3"><span className="text-muted">{text}</span><Button variant="secondary" onClick={() => { s.selectModule(module); go(to) }}>{label}</Button></p>
}

export function StrengthTab({ p, who, tick, changed, open }: TabProps) {
  const { data, err, reload } = useLoad(() => Promise.all([get<ParityResults>(p.project_id, '/parity/results'), get<{ conversions: Conversion[] }>(p.project_id, '/conversions')]), tick)
  const { busy, err: actErr, act } = useAct(() => { reload(); changed() })
  if (!data) return err ? <ErrorPanel error={err} onRetry={reload} /> : <SkeletonRows />
  const [{ history, regression: g, result }, { conversions }] = data
  const planted = conversions.filter((c) => c.origin === 'planted_bug'), tried = history.filter((h) => planted.some((c) => c.version === h.conversion))
  return (
    <div className="space-y-4">
      <ErrorPanel error={actErr} />
      <p className="text-sm text-muted max-w-3xl">Good tests notice a mistake. These checks try to fool them, so that a green result means something.</p>
      <Panel title="Inputs no test has used" actions={<Button variant="secondary" disabled={!!busy || !result} title={result ? '' : 'Run the tests first'} onClick={() => act('fresh', () => post(p.project_id, '/regression', { actor: who }))}>{busy === 'fresh' ? 'Running…' : 'Try new inputs'}</Button>}><p className="px-4 py-3 text-sm">{g ? <><b className={g.passed < g.run ? 'text-fail' : 'text-pass'}>{g.passed} of {g.run} match</b> with version {g.basis.conversion}.{g.added > 0 && ` ${g.added} that differed are tests now.`}</> : 'Not tried yet. Up to 24 random inputs run on both programs. Those that differ become tests.'}</p></Panel>
      <Panel title="A planted mistake" actions={p.example ? <Button variant="secondary" onClick={() => open('code')}>Go to Code</Button> : undefined}><div className="px-4 py-3 text-sm">{tried.length ? tried.map((h) => <p key={h.version}>Version {h.conversion} has a planted mistake. <b className={h.metrics.all_match ? 'text-fail' : 'text-pass'}>{h.metrics.all_match ? 'The tests did not notice it.' : `The tests noticed it: ${h.metrics.total - h.metrics.passed} of ${h.metrics.total} do not match.`}</b></p>) : p.example ? <p>This example has a version with a planted mistake. Choose it under Code, then run the tests: they should fail.</p> : <p>Only the withdrawal example brings a version with a planted mistake.</p>}</div></Panel>
      <Panel title="Many small changes (mutation testing)"><div className="px-4 py-3 text-sm space-y-3"><p>The Test lab makes many copies of a translation, each with one small change, and counts how many the tests notice. It works on CardDemo programs with their own accepted tests, not on the tests of this project.</p>{p.module ? <LabLink module={p.module} to="/parity" text="" label={`Open ${p.module} in the Test lab`} /> : <p className="text-muted">This program is not a CardDemo program, so it is not in the Test lab. <Link className="text-accent underline" to="/programs">Choose a CardDemo program</Link></p>}</div></Panel>
    </div>
  )
}

export function RepairsTab({ p, tick, open }: TabProps) {
  const { data, err, reload } = useLoad(() => Promise.all([get<{ conversions: Conversion[] }>(p.project_id, '/conversions').then((r) => r.conversions), p.parity ? post<Diagnosis>(p.project_id, '/diagnose').then((d) => d.fixes) : Promise.resolve([] as Diagnosis['fixes'])]), tick)
  if (!data) return err ? <ErrorPanel error={err} onRetry={reload} /> : <SkeletonRows />
  const [all, fixes] = data, repairs = all.filter((c) => c.parent_version)
  return (
    <div className="space-y-4">
      <Panel title="Corrected versions">{!repairs.length ? <Empty>No version corrects an earlier one yet. When a test fails, ask for a correction under Failures and fixes.</Empty> : <table className="data"><thead><tr><th>Version</th><th>Corrects</th><th>Made by</th><th>What was asked</th><th>State</th><th>When</th></tr></thead><tbody>{repairs.map((c) => <tr key={c.version}><td><button className="text-accent underline" onClick={() => open('code')}>Version {c.version}</button></td><td>Version {c.parent_version}</td><td>{ORIGIN[c.origin]}</td><td>{c.instructions || 'To make the failed tests pass'}</td><td><Status of={c.state} /></td><td className="whitespace-nowrap">{day(c.created_at)}</td></tr>)}</tbody></table>}</Panel>
      <Panel title="Corrections that the tests confirm">{!fixes.length ? <Empty>None yet. A correction is kept here once an engineer accepted it and every test matches.</Empty> : <table className="data"><thead><tr><th>Looked like</th><th>Correction</th><th>Rules</th><th>Versions</th><th>Accepted by</th></tr></thead><tbody>{fixes.map((x) => <tr key={x.artifact_id}><td>{x.category}</td><td>{x.correction}</td><td className="font-mono">{x.rule_ids.join(', ') || '-'}</td><td>{x.conversion_versions.join(' to ')}</td><td>{x.approved_by ?? '-'}</td></tr>)}</tbody></table>}</Panel>
    </div>
  )
}

export function LogsTab({ p, tick, run }: TabProps & { run: Pipeline | null }) {
  const { data, err, reload } = useLoad(() => Promise.all([get<{ executions: Execution[] }>(p.project_id, '/executions').then((r) => r.executions), get<Anomalies>(p.project_id, '/anomalies')]), tick)
  const [all, setAll] = useState(false)
  if (!data) return err ? <ErrorPanel error={err} onRetry={reload} /> : <SkeletonRows />
  const [runs, odd] = data
  return (
    <div className="space-y-4">
      <Panel title="Unusual behavior detected"><div className="px-4 py-3 text-sm space-y-1">{odd.flagged.map((f) => <p key={f.test_id + f.runtime}><b className="text-warn">{f.test_id} on {f.runtime === 'cobol' ? 'GnuCOBOL' : 'Python'}</b> {f.why}</p>)}{odd.available && !odd.flagged.length && <p>No run stands out.</p>}{odd.notes.map((n) => <p key={n} className="text-muted">{n}</p>)}<details><summary className="text-muted">How it is measured</summary><p className="pt-1">{odd.method}. {odd.note}</p></details></div></Panel>
      <Panel title="Runs of both programs">{!runs.length ? <Empty>Nothing ran yet.</Empty> : <table className="data"><thead><tr><th>Program</th><th>When</th><th>Result</th><th>Tests</th><th>Code</th><th>Suite</th><th>Message</th></tr></thead><tbody>{(all ? runs : runs.slice(0, 10)).map((e) => <tr key={e.runtime + e.version}><td>{e.runtime === 'cobol' ? 'Original' : 'Converted code'}</td><td className="whitespace-nowrap">{day(e.created_at)}</td><td><Status of={e.status} /></td><td>{e.tests}</td><td>{e.conversion_version ? `Version ${e.conversion_version}` : e.source_revision}</td><td>{e.test_suite_version}</td><td className="font-mono whitespace-pre-wrap max-w-xl">{e.error || '-'}{e.diagnostics?.map((d, i) => <span key={i} className="block">line {d.line}: {d.text}</span>)}</td></tr>)}</tbody></table>}{runs.length > 10 && !all && <div className="p-3"><Button variant="secondary" onClick={() => setAll(true)}>Show all {runs.length}</Button></div>}</Panel>
      {run && run.log.length > 0 && <Panel title="Log of the last pipeline run"><pre tabIndex={0} className="font-mono text-[13px] whitespace-pre-wrap p-4 max-h-96 overflow-auto">{run.log.join('\n')}</pre></Panel>}
    </div>
  )
}
