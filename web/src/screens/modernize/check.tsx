// The tabs that show evidence: comparison, failures, traceability, approval, documents and history.
import { useState } from 'react'
import { Button, Chip, Empty, ErrorPanel, Panel, SkeletonRows, buttonClass } from '../../ui'
import { Decide, type TabProps } from './build'
import { fileUrl, get, post, type Anomalies, type AuditEvent, type Compared, type Conversion, type Diagnosis, type Documents, type Failure, type Matrix, type ParityResults, type Readiness, type TraceRow } from './client'
import { AREA, Beside, FIELD, Figures, Markdown, Stale, Status, day, diffPlace, dots, useAct, useLoad, words } from './parts'

const POLICY: Record<string, string> = { exact: 'Exact', lines: 'Without spaces at line ends', decimal: 'Numbers by value', fields: 'Named fields', normalized: 'Chosen changes', records: 'Record fields' }
const OPTION: Record<string, string> = { outer_spaces: 'Outer spaces', runs_of_spaces: 'Runs of spaces', case: 'Upper and lower case' }

export function ComparisonTab({ p, who, tick, changed, open }: TabProps) {
  const { data, err, reload } = useLoad(() => get<ParityResults>(p.project_id, '/parity/results'), tick)
  const odd = useLoad(() => get<Anomalies>(p.project_id, '/anomalies'), tick)
  const { busy, err: actErr, act } = useAct(() => { reload(); odd.reload(); changed() })
  const [policy, setPolicy] = useState('')
  const [options, setOptions] = useState<string[]>([])
  const [only, setOnly] = useState(false)
  const [pick, setPick] = useState<string | null>(null)
  if (!data) return err ? <ErrorPanel error={err} onRetry={reload} /> : <SkeletonRows />
  const r = data.result, name = policy || r?.policy.name || Object.keys(data.policies)[0]
  const shown = r?.tests.filter((t) => !only || t.comparison_status !== 'passed') ?? []
  const t = shown.find((x) => x.test_id === pick) ?? shown.find((x) => x.comparison_status !== 'passed') ?? shown[0]
  const run = () => act('run', () => post(p.project_id, '/parity/run', { policy: { name, options: name === 'normalized' ? options : [] }, again: true, actor: who }))
  const fresh = data.regression
  return (
    <div className="space-y-4">
      <ErrorPanel error={actErr ?? err} />
      <Stale what="This comparison is" changed={r?.stale ?? []} />
      <Panel title={r ? `Version ${r.basis.conversion} of the code on suite ${r.basis.suite}` : 'Comparison'} actions={<>
        <label className="text-sm flex items-center gap-2">Compare<select className={FIELD} value={name} onChange={(e) => setPolicy(e.target.value)}>{Object.keys(data.policies).map((k) => <option key={k} value={k}>{POLICY[k] ?? k}</option>)}</select></label>
        <Button disabled={!!busy || !p.conversion || !p.suite} title={!p.conversion ? 'Convert the code first' : !p.suite ? 'Generate tests first' : ''} onClick={run}>{busy === 'run' ? 'Running both programs…' : r ? 'Run again' : 'Run both programs'}</Button></>}>
        <p className="px-4 py-2 text-sm text-muted border-b border-line">{data.policies[name]}{name === 'normalized' && <span className="inline-flex gap-4 ml-3">{data.normalize.map((o) => <label key={o} className="inline-flex gap-1.5 items-center text-ink"><input type="checkbox" checked={options.includes(o)} onChange={(e) => setOptions(e.target.checked ? [...options, o] : options.filter((x) => x !== o))} />{OPTION[o] ?? o}</label>)}</span>}</p>
        {r ? <Figures m={r.metrics} /> : <Empty>The two programs were not compared yet. Each test runs on GnuCOBOL and on the converted code; the original decides the right output.</Empty>}
        {r?.errors.map((e) => <pre key={e.runtime} className="px-4 py-3 border-t border-line font-mono text-[13px] whitespace-pre-wrap text-fail">{e.runtime === 'cobol' ? 'Original' : 'Converted code'}: {words(e.status)}{'\n'}{e.text}</pre>)}
      </Panel>
      {r && <div className="grid xl:grid-cols-[26rem_1fr] gap-4 items-start">
        <Panel title="Tests" actions={<label className="text-sm flex items-center gap-1.5"><input type="checkbox" checked={only} onChange={(e) => setOnly(e.target.checked)} />Only what does not match</label>}>
          {shown.length ? <ul className="max-h-[36rem] overflow-auto">{shown.map((x) => <li key={x.test_id}><button aria-pressed={x === t} onClick={() => setPick(x.test_id)} className={`w-full text-left px-4 py-2 border-b border-line text-sm flex gap-3 items-start ${x === t ? 'bg-tint' : 'hover:bg-elevated'}`}><span className="font-mono text-muted">{x.test_id}</span><span className="flex-1">{x.title}</span><Status of={x.comparison_status} text={x.comparison_status === 'failed' ? 'Differs' : undefined} /></button></li>)}</ul> : <Empty>Every test matches.</Empty>}
        </Panel>
        {t && <OneTest t={t} exact={r.policy.name === 'exact'} onFailure={() => open('failures')} />}
      </div>}
      <div className="grid lg:grid-cols-2 gap-4 items-start">
        <Panel title="New inputs" actions={<Button variant="secondary" disabled={!!busy || !r} onClick={() => act('fresh', () => post(p.project_id, '/regression', { actor: who }))}>{busy === 'fresh' ? 'Running…' : 'Try new inputs'}</Button>}>
          <p className="px-4 py-3 text-sm">{fresh ? <><b className={fresh.passed < fresh.run ? 'text-fail' : 'text-pass'}>{fresh.passed} of {fresh.run} match</b> on inputs no test held, with version {fresh.basis.conversion}.{fresh.added > 0 && ` ${fresh.added} that differed are tests now.`}</> : 'Up to 24 random inputs that no test holds. Those that differ are kept as tests.'}</p>
        </Panel>
        <Panel title="Unusual runs"><div className="px-4 py-3 text-sm space-y-1">{odd.data ? <>
          {odd.data.flagged.map((f) => <p key={f.test_id + f.runtime}><b className="text-warn">{f.test_id} on {f.runtime === 'cobol' ? 'GnuCOBOL' : 'Python'}</b> {f.why}</p>)}
          {odd.data.available && !odd.data.flagged.length && <p>No run stands out from the {odd.data.observations.cobol + odd.data.observations.python} runs so far ({odd.data.method}).</p>}
          {odd.data.notes.map((n) => <p key={n} className="text-muted">{n}</p>)}<p className="text-muted">{odd.data.note}</p></> : odd.err ? <ErrorPanel error={odd.err} /> : <div className="skeleton w-1/2" />}</div></Panel>
      </div>
      {r && <p className="text-sm text-muted">{r.note}</p>}
      {data.history.length > 1 && <details className="text-sm"><summary className="cursor-pointer font-semibold">Earlier comparisons ({data.history.length - 1})</summary><div className="overflow-x-auto mt-2"><table className="data"><thead><tr><th>Run</th><th>When</th><th>Code</th><th>Suite</th><th>Compared</th><th>Match</th></tr></thead><tbody>{data.history.slice(1).map((h) => <tr key={h.version}><td>{h.version}</td><td>{day(h.created_at)}</td><td>Version {h.conversion}</td><td>{h.suite}</td><td>{POLICY[h.policy] ?? h.policy}</td><td>{h.metrics.passed} of {h.metrics.total}</td></tr>)}</tbody></table></div></details>}
    </div>
  )
}

function OneTest({ t, exact, onFailure }: { t: Compared; exact: boolean; onFailure: () => void }) {
  const a = t.cobol_execution, b = t.python_execution
  const files = [...new Set([...Object.keys(t.files.cobol), ...Object.keys(t.files.python)])].sort()
  return (
    <Panel title={<><span className="font-mono text-muted text-base">{t.test_id}</span> {t.title}</>} actions={<Status of={t.comparison_status} text={t.comparison_status === 'failed' ? 'Differs' : undefined} />}>
      <div className="p-4 space-y-4 text-sm">
        <div className="flex flex-wrap gap-x-8 gap-y-2"><div><span className="text-muted">Input</span><pre className="font-mono text-[13px]">{t.stdin || (t.input_files.length ? t.input_files.map((f) => f.name).join('\n') : '(nothing)')}</pre></div>
          <div><span className="text-muted">Rules this run reaches</span><p className="font-mono text-[13px]">{t.business_rule_ids.join(', ') || 'none'}</p></div>
          <div><span className="text-muted">Exit code</span><p className="font-mono text-[13px]">{a.exit_code ?? '-'} and {b.exit_code ?? '-'}</p></div></div>
        {t.differences.length > 0 && <div className="overflow-x-auto border border-line rounded-md"><table className="data"><thead><tr><th>Where</th><th>Original</th><th>Converted code</th></tr></thead><tbody>{t.differences.map((d, i) => <tr key={i}><td>{diffPlace(d)}</td><td className="font-mono whitespace-pre-wrap text-pass">{dots(d.expected)}</td><td className="font-mono whitespace-pre-wrap text-fail">{dots(d.actual)}</td></tr>)}</tbody></table></div>}
        <Beside left={a.stdout} right={b.stdout} exact={exact} />
        {files.map((f) => <details key={f} open={t.differences.some((d) => d.where.startsWith(f))}><summary className="cursor-pointer font-semibold mb-2">File {f}</summary><Beside left={t.files.cobol[f] ?? '(not written)'} right={t.files.python[f] ?? '(not written)'} exact={exact} /></details>)}
        {(a.stderr || b.stderr) && <details open={b.status !== 'completed'}><summary className="cursor-pointer font-semibold">Error stream (shown, not compared)</summary><pre tabIndex={0} className="font-mono text-[13px] whitespace-pre-wrap mt-1 max-h-60 overflow-auto">{a.stderr && `Original:\n${a.stderr}\n`}{b.stderr && `Converted code:\n${b.stderr}`}</pre></details>}
        {t.engineer_expected && <p className={t.engineer_expected.original_agrees ? 'text-pass' : 'text-warn'}>{t.engineer_expected.original_agrees ? 'The original does what the engineer expected.' : 'The original does not do what the engineer expected. The original still decides; find out which one is right.'}</p>}
        {t.comparison_status !== 'passed' && <Button variant="secondary" onClick={onFailure}>Look at the cause</Button>}
      </div>
    </Panel>
  )
}

export function FailuresTab({ p, who, tick, changed, ai }: TabProps & { ai: string }) {
  const { data: versions, err, reload } = useLoad(() => get<{ conversions: Conversion[] }>(p.project_id, '/conversions').then((r) => r.conversions), tick)
  const d = useLoad(() => (p.parity ? post<Diagnosis>(p.project_id, '/diagnose') : Promise.resolve(null)), `${tick}/${p.parity?.version}`)
  const { busy, err: actErr, act } = useAct(() => { reload(); d.reload(); changed() })
  const [more, setMore] = useState<Record<string, Failure>>({})
  const [say, setSay] = useState('')
  const proposed = versions?.find((c) => c.state === 'proposed')
  if (!p.parity) return <Panel><Empty>Run the comparison first. What does not match shows up here with its likely cause.</Empty></Panel>
  if (!d.data || !versions) return d.err || err ? <ErrorPanel error={d.err ?? err} onRetry={() => { d.reload(); reload() }} /> : <SkeletonRows />
  const found = d.data.failures
  return (
    <div className="space-y-4">
      <ErrorPanel error={actErr} />
      <Stale what="This comparison is" changed={d.data.stale} />
      {proposed && <Decide p={p} c={proposed} who={who} busy={!!busy} act={act} />}
      {!found.length ? <Panel><Empty>Nothing differs in version {d.data.conversion_version} of the code.</Empty></Panel> : <>
        <Panel title={`Correct version ${d.data.conversion_version}`} actions={<Button disabled={!!busy} onClick={() => act('fix', () => post(p.project_id, '/regenerate', { conversion_version: d.data!.conversion_version, instructions: say, actor: who }))}>{busy === 'fix' ? `${ai} is correcting…` : `Ask ${ai} for a corrected version`}</Button>}>
          <label className="block p-4 text-sm"><span className="block text-muted mb-1">What the correction should follow (optional). The failed tests are sent along.</span><textarea rows={2} className={AREA} value={say} onChange={(e) => setSay(e.target.value)} /></label>
        </Panel>
        {found.map((f0) => { const f = more[f0.test_id] ?? f0; return (
          <Panel key={f.test_id} title={<><span className="font-mono text-muted text-base">{f.test_id}</span> {f.title}</>} actions={<Chip tone="fail">{f.category}</Chip>}>
            <div className="p-4 grid lg:grid-cols-2 gap-x-8 gap-y-4 text-sm">
              <div><h3 className="font-semibold mb-1">What was observed</h3>{f.observed.map((o, i) => <p key={i} className="mb-1">{diffPlace(o)}<br /><span className="font-mono text-pass whitespace-pre-wrap">{dots(o.expected)}</span><br /><span className="font-mono text-fail whitespace-pre-wrap">{dots(o.actual)}</span></p>)}{f.error && <pre className="font-mono text-[13px] whitespace-pre-wrap max-h-40 overflow-auto">{f.error}</pre>}<p className="text-muted">The first line is from the original. A dot is a space at the end of a line.</p></div>
              <div><h3 className="font-semibold mb-1">What may be behind it <Chip tone="warn">Suspected</Chip></h3><p>{f.suspected_cause}</p><p className="mt-1">{f.suggested_correction}</p>
                {f.model_cause ? <p className="mt-2 border-l-2 border-rule pl-3">{f.model_cause} {f.model_correction}<span className="block text-muted">Suggested by {f.model}, not confirmed</span></p> : <button className="mt-2 text-accent underline disabled:opacity-40" disabled={!!busy} onClick={() => act(f.test_id, async () => { const r = await post<Diagnosis>(p.project_id, '/diagnose', { test_id: f.test_id, use_model: true }); if (r.failures[0]) setMore((m) => ({ ...m, [f.test_id]: r.failures[0] })) })}>{busy === f.test_id ? 'Asking…' : `Ask ${ai} to explain`}</button>}</div>
              <div><h3 className="font-semibold mb-1">COBOL lines</h3><Lines of={f.cobol_evidence} none="No line could be tied to this difference." /></div>
              <div><h3 className="font-semibold mb-1">Python lines</h3><Lines of={f.python_evidence} none="The code has no TRACE comment that leads here." /></div>
              {f.rules.length > 0 && <p className="lg:col-span-2">Rule: {f.rules.map((r) => <span key={r.rule_id}><b>{r.rule_id} {r.title}</b> ({words(r.review_status).toLowerCase()}) <span className="font-mono text-[13px]">{r.condition}</span> </span>)}</p>}
              {f.earlier_fixes.length > 0 && <p className="lg:col-span-2 text-muted">Helped before: {f.earlier_fixes.map((x) => x.correction).join(' ')}</p>}
            </div>
          </Panel>) })}
      </>}
      {d.data.fixes.length > 0 && <Panel title="Corrections that the tests confirm"><table className="data"><thead><tr><th>Looked like</th><th>Correction</th><th>Rules</th><th>Versions</th><th>Accepted by</th></tr></thead><tbody>{d.data.fixes.map((x) => <tr key={x.artifact_id}><td>{x.category}</td><td>{x.correction}</td><td className="font-mono">{x.rule_ids.join(', ') || '-'}</td><td>{x.conversion_versions.join(' to ')}</td><td>{x.approved_by ?? '-'}</td></tr>)}</tbody></table></Panel>}
    </div>
  )
}

const Lines = ({ of, none }: { of: { line: number; code: string }[]; none: string }) => of.length ? <pre className="font-mono text-[13px] leading-5 overflow-auto">{of.map((l) => `${String(l.line).padStart(4)}  ${l.code}`).join('\n')}</pre> : <p className="text-muted">{none}</p>

/** The rows that hold every word of the search and fit the filter, in the chosen order. */
export function pickRows(rows: TraceRow[], text: string, only: string, by: 'start' | 'rule_id' | 'result') {
  const want = text.toLowerCase().split(/\s+/).filter(Boolean)
  const fits: Record<string, (r: TraceRow) => boolean> = { failed: (r) => r.tone === 'fail', untested: (r) => !r.tests.length, unapproved: (r) => r.review_status !== 'approved', unmapped: (r) => !r.target_lines }
  return rows.filter((r) => { const all = Object.values(r).flat().join(' ').toLowerCase(); return want.every((w) => all.includes(w)) && (fits[only]?.(r) ?? true) })
    .sort((a, b) => (by === 'start' ? 0 : String(a[by] ?? '\uffff').localeCompare(String(b[by] ?? '\uffff'))) || a.start - b.start)
}

export function TraceabilityTab({ p, tick }: TabProps) {
  const { data, err, reload } = useLoad(() => get<Matrix>(p.project_id, '/traceability'), tick)
  const [text, setText] = useState('')
  const [only, setOnly] = useState('')
  const [by, setBy] = useState<'start' | 'rule_id' | 'result'>('start')
  if (!data) return err ? <ErrorPanel error={err} onRetry={reload} /> : <SkeletonRows />
  const rows = pickRows(data.rows, text, only, by), s = data.summary
  const gaps = [[s.untested.length && `No test reaches ${s.untested.join(', ')}.`], [s.unapproved.length && `Not approved: ${s.unapproved.join(', ')}.`], [s.without_code.length && `Not found in the code: ${s.without_code.join(', ')}.`], [s.conditions_without_rule && `${s.conditions_without_rule} conditions have no rule.`], [data.unmapped_code.length && `Code without a COBOL source: ${data.unmapped_code.map((u) => `${u.name} (${u.start}-${u.end})`).join(', ')}.`]].flat().filter(Boolean)
  return (
    <div className="space-y-4">
      <Stale what="The test results here are" changed={data.stale} />
      {gaps.length > 0 && <p className="text-sm text-warn">{gaps.join(' ')}</p>}
      <Panel title="From COBOL to the decision" actions={<><a className={buttonClass('secondary')} href={fileUrl(p.project_id, '/traceability?format=csv')} download>CSV</a><a className={buttonClass('secondary')} href={fileUrl(p.project_id, '/traceability?format=md')} download>Markdown</a></>}>
        <div className="px-4 py-3 border-b border-line flex flex-wrap gap-4 text-sm items-center">
          <label className="flex items-center gap-2">Search<input className={`${FIELD} w-56`} value={text} onChange={(e) => setText(e.target.value)} placeholder="Rule, line, test, reviewer" /></label>
          <label className="flex items-center gap-2">Show<select className={FIELD} value={only} onChange={(e) => setOnly(e.target.value)}><option value="">Everything</option><option value="failed">With a failed test</option><option value="untested">Without a test</option><option value="unapproved">Not approved</option><option value="unmapped">Not found in the code</option></select></label>
          <label className="flex items-center gap-2">Order<select className={FIELD} value={by} onChange={(e) => setBy(e.target.value as typeof by)}><option value="start">COBOL line</option><option value="rule_id">Rule</option><option value="result">Result</option></select></label>
          <span className="text-muted">{rows.length} of {data.rows.length}</span>
        </div>
        {!rows.length ? <Empty>{data.rows.length ? 'No row fits.' : 'No rules and no conditions to follow.'}</Empty> : <table className="data"><thead><tr><th>COBOL lines</th><th>Business rule</th><th>Review</th><th>Code lines</th><th>Outcomes tested</th><th>Tests</th><th>Result</th><th>Final decision</th></tr></thead><tbody>
          {rows.map((r, i) => <tr key={i}><td className="font-mono whitespace-nowrap" title={r.source_file}>{r.source_lines}</td><td className="min-w-48">{r.rule_id && <span className="font-mono text-muted">{r.rule_id} v{r.rule_version} </span>}{r.rule_title}</td><td><Status of={r.review_status} text={r.review_status === 'pending' ? 'Not reviewed' : undefined} />{r.reviewer && <span className="block text-muted">{r.reviewer}</span>}</td><td className="font-mono" title={r.mapping}>{r.target_lines ?? <span className="text-warn font-sans">{r.mapping}</span>}</td><td>{r.outcomes_tested}</td><td title={r.tests.join(', ')}>{r.tests.length ? `${r.tests.length}: ${r.tests.slice(0, 3).join(', ')}${r.tests.length > 3 ? '…' : ''}` : 'none'}</td><td><Chip tone={r.tone === 'none' ? 'warn' : r.tone}>{r.result}</Chip></td><td>{r.approval}</td></tr>)}
        </tbody></table>}
      </Panel>
      <p className="text-sm text-muted">A rule counts as tested when the run of the original executed one of its lines. Rules here: {data.origin}.</p>
    </div>
  )
}

export function ApprovalTab({ p, who, tick, changed }: TabProps) {
  const { data, err, reload } = useLoad(() => get<Readiness>(p.project_id, '/approval'), tick)
  const [comment, setComment] = useState('')
  const [read, setRead] = useState(false)
  const { busy, err: actErr, act } = useAct(() => { reload(); changed(); setComment(''); setRead(false) })
  if (!data) return err ? <ErrorPanel error={err} onRetry={reload} /> : <SkeletonRows />
  const d = data.decision, blocked = data.blocking.length > 0
  const decide = (decision: string) => act(decision, () => post(p.project_id, '/approval', { decision, actor: who, comment, acknowledge: read }))
  const points = (title: string, items: string[], tone: string) => items.length > 0 && <div><h3 className={`font-semibold ${tone}`}>{title}</h3><ul className="list-disc pl-5 space-y-0.5">{items.map((x) => <li key={x}>{x}</li>)}</ul></div>
  return (
    <div className="space-y-4">
      <ErrorPanel error={actErr ?? err} />
      {d && <div className={`border rounded-md px-4 py-3 text-sm ${!d.valid ? 'border-warn-border bg-warn-bg' : d.decision === 'approved' ? 'border-pass-border bg-pass-bg' : 'border-fail-border bg-fail-bg'}`}><b>{words(d.decision)} by {d.actor}</b>, {day(d.created_at)}. {d.comment}{!d.valid && <b className="block text-warn">This decision no longer counts: {d.changed.join(' and ')} changed.</b>}</div>}
      {data.metrics && <Panel title={`Version ${data.conversion_version} of the code`}><Figures m={data.metrics} /></Panel>}
      <Panel title="Before you decide"><div className="p-4 space-y-4 text-sm">
        <p>Rules: {data.rules.approved} approved, {data.rules.pending} not decided, {data.rules.rejected} rejected.</p>
        {points('Must be solved before approval', data.blocking, 'text-fail')}{points('Open points', data.open, 'text-warn')}{points('Known limits', data.limits, '')}
      </div></Panel>
      <Panel title="Your decision"><div className="p-4 space-y-3 text-sm">
        <label className="block"><span className="block text-muted mb-1">Comment (needed to reject or to ask for changes)</span><textarea rows={2} className={AREA} value={comment} onChange={(e) => setComment(e.target.value)} /></label>
        {data.open.length > 0 && !blocked && <label className="flex gap-2 items-center"><input type="checkbox" checked={read} onChange={(e) => setRead(e.target.checked)} />I read the open points</label>}
        <div className="flex flex-wrap gap-2 items-center">
          <Button variant="pass" disabled={!!busy || !who || blocked || (data.open.length > 0 && !read)} onClick={() => decide('approved')}>Approve version {data.conversion_version ?? ''}</Button>
          <Button variant="secondary" disabled={!!busy || !who || !comment.trim()} onClick={() => decide('changes_requested')}>Ask for changes</Button><Button variant="danger" disabled={!!busy || !who || !comment.trim()} onClick={() => decide('rejected')}>Reject</Button>
          {!who && <span className="text-warn">Enter your name at the top first.</span>}
        </div></div></Panel>
    </div>
  )
}

export function DocumentsTab({ p, who, tick, changed }: TabProps) {
  const [version, setVersion] = useState('')
  const { data, err, reload } = useLoad(() => get<Documents>(p.project_id, `/documentation${version && `?version=${version}`}`), `${tick}/${version}`)
  const { busy, err: actErr, act } = useAct(() => { setVersion(''); reload(); changed() })
  const [file, setFile] = useState('')
  if (!data) return err ? <ErrorPanel error={err} onRetry={reload} /> : <SkeletonRows />
  const d = data.document, names = Object.keys(d?.files ?? {}), open = names.includes(file) ? file : names[0]
  return (
    <div className="space-y-4">
      <ErrorPanel error={actErr ?? err} />
      <Stale what="These documents are" changed={d?.stale ?? []} />
      <div className="flex flex-wrap gap-3 items-center">
        <Button disabled={!!busy} onClick={() => act('gen', () => post(p.project_id, '/documentation/generate', { actor: who }))}>{busy ? 'Writing…' : d ? 'Generate again' : 'Generate the documents'}</Button>
        {d && <a className={buttonClass('secondary')} href={fileUrl(p.project_id, '/export')} download>Download the whole package</a>}
        {data.versions.length > 1 && <label className="text-sm flex items-center gap-2">Version<select className={FIELD} value={version || data.versions[0].version} onChange={(e) => setVersion(e.target.value)}>{data.versions.map((v) => <option key={v.version} value={v.version}>{v.version}, {day(v.created_at)}{v.stale.length ? ', out of date' : ''}</option>)}</select></label>}
      </div>
      {!d ? <Panel><Empty>Seven Markdown documents, written from the stored results. No model writes any of it.</Empty></Panel> : <div className="grid lg:grid-cols-[16rem_1fr] gap-4 items-start">
        <Panel><ul>{names.map((n) => <li key={n}><button aria-pressed={n === open} onClick={() => setFile(n)} className={`w-full text-left px-4 py-2 border-b border-line text-sm ${n === open ? 'bg-tint font-semibold' : 'hover:bg-elevated'}`}>{n}</button></li>)}</ul></Panel>
        <Panel title={open} actions={<a className={buttonClass('secondary')} href={fileUrl(p.project_id, `/documentation/download?file=${open}&version=${d.version}`)} download>Download</a>}><div className="p-5 text-sm"><Markdown text={d.files[open]} /></div></Panel>
      </div>}
    </div>
  )
}

export function HistoryTab({ p, tick }: TabProps) {
  const [type, setType] = useState('')
  const [actor, setActor] = useState('')
  const { data, err, reload } = useLoad(() => get<{ events: AuditEvent[]; types: string[] }>(p.project_id, `/audit?event_type=${encodeURIComponent(type)}`), `${tick}/${type}`)
  if (!data) return err ? <ErrorPanel error={err} onRetry={reload} /> : <SkeletonRows />
  const people = [...new Set(data.events.map((e) => e.actor_id))].sort(), rows = data.events.filter((e) => !actor || e.actor_id === actor)
  const about = (e: AuditEvent) => Object.entries(e.metadata).filter(([, v]) => v !== '' && v != null && !(Array.isArray(v) && !v.length)).map(([k, v]) => `${k.replace(/_/g, ' ')}: ${typeof v === 'object' ? JSON.stringify(v) : v}`).join('; ')
  return (
    <Panel title="History" actions={<>
      <label className="text-sm flex items-center gap-2">Event<select className={FIELD} value={type} onChange={(e) => setType(e.target.value)}><option value="">All</option>{data.types.map((t) => <option key={t} value={t}>{words(t.toLowerCase())}</option>)}</select></label>
      <label className="text-sm flex items-center gap-2">Who<select className={FIELD} value={actor} onChange={(e) => setActor(e.target.value)}><option value="">Everyone</option>{people.map((x) => <option key={x}>{x}</option>)}</select></label></>}>
      <p className="px-4 py-2 text-sm text-muted border-b border-line">Events are only ever added. Names are as people gave them; LegacyGuard has no sign-in.</p>
      {rows.length ? <table className="data"><thead><tr><th>When</th><th>What happened</th><th>Who</th><th>About</th><th>Details</th></tr></thead><tbody>{rows.map((e) => <tr key={e.event_id}><td className="whitespace-nowrap">{day(e.timestamp)}</td><td className="font-medium whitespace-nowrap">{words(e.event_type.toLowerCase())}</td><td>{e.actor_id}</td><td className="font-mono whitespace-nowrap">{e.artifact_id}{e.artifact_version != null && ` v${e.artifact_version}`}</td><td className="break-words max-w-xl">{about(e)}</td></tr>)}</tbody></table> : <Empty>No event fits.</Empty>}
    </Panel>
  )
}
