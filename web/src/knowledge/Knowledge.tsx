import { useEffect, useState } from 'react'
import { call, USE_FIXTURES } from '../api'
import { Button, Panel, Chip } from '../ui'
import { useStore } from '../store'
import { knowledgeProject } from '../saved'
import { useMe } from '../SignIn'
import type { State, Rule, Ref, Doc, Result } from './types'
import Explorer from './Explorer'
import Workflow from './Workflow'
import Samples from './Samples'
import Policies from './Policies'
import './knowledge.css'

const statuses = ['pending', 'needs_clarification', 'approved', 'rejected']
const tabs = [
  'Intelligence',
  'Dependencies',
  'Business model',
  'Engineer review',
  'Knowledge base',
  'Search lab',
  'Assistant',
  'Policies',
]
const label = (s: string) => s.replaceAll('_', ' ')
const location = (r: Ref) => r.file_id + ' · ' + r.start_line + '–' + r.end_line
function download(name: string, text: string) {
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([text], { type: 'text/plain' }))
  a.download = name
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 500)
}
function diagram(s: State) {
  const clean = (str: string) =>
    str
      .replaceAll('>=', ' at least ')
      .replaceAll('<=', ' at most ')
      .replaceAll('>', ' above ')
      .replaceAll('<', ' below ')
      .replaceAll('=', ' equals ')
      .replace(/[^a-z0-9 -]/gi, ' ')
      .slice(0, 140)
  const lines = ['flowchart TD']
  s.rules.forEach((r, i) => {
    lines.push(`R${i}["${clean(r.business_process + ' ' + r.title)}"]`)
    const arms = r.arms?.length ? r.arms : [{ label: 'action', action: r.action }]
    arms.forEach((a, j) =>
      lines.push(`R${i} -->|${clean(a.label)}| A${i}x${j}["${clean(a.action) || 'No explicit action'}"]`),
    )
  })
  return lines.join('\n')
}

/** `start` is the tab to open with, `record` the project. Its saved record opens by itself, when there is one. */
export default function Knowledge({ start = 0, record = '' }: { start?: number; record?: string }) {
  const store = useStore()
  const me = useMe()
  const [project, setProject] = useState(() => record || localStorage.getItem('lg.knowledge') || store.currentId)
  const [reviewer, setReviewer] = useState(() => localStorage.getItem('lg-engineer') ?? '')
  const [files, setFiles] = useState<File[]>([])
  const [s, setState] = useState<State>()
  const [tab, setTab] = useState(start)
  const [id, setId] = useState(() => new URLSearchParams(window.location.search).get('rule') ?? '')
  const [filter, setFilter] = useState('')
  const [term, setTerm] = useState('')
  const [source, setSource] = useState<Ref>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [results, setResults] = useState<Record<string, Result>>({})
  const [query, setQuery] = useState('')
  const [approved, setApproved] = useState(false)
  const [kind, setKind] = useState('')
  const [history, setHistory] = useState('')
  const [doc, setDoc] = useState<Doc>()
  const path = '/api/projects/' + encodeURIComponent(project)
  const scope = { source_revision: s?.source_revision }
  const a = s?.static_analysis
  const r = s?.rules.find((x) => x.rule_id === id)
  const risk = s?.risk_assessment
  const selected = s?.rules.filter(
    (x) =>
      (!filter || x.review_status === filter) &&
      [x.title, x.description, x.rule_id, x.business_process].join(' ').toLowerCase().includes(term.toLowerCase()),
  )
  const count = (k: string) => s?.rules.filter((x) => x.review_status === k).length || 0
  const done = count('approved') + count('rejected')
  async function run(task: () => Promise<void>) {
    setBusy(true)
    setError('')
    try {
      await task()
    } catch (e) {
      setError(String(e))
    } finally {
      setBusy(false)
    }
  }
  async function update(url: string, body?: unknown) {
    take(await call<State>(body ? 'POST' : 'GET', path + url, body))
  }
  function take(next: State) {
    setState(next)
    setResults({})
    setHistory('')
    setSource(undefined)
    setDoc(undefined)
    knowledgeProject.set(next.project_id)
    if (next.source_revision !== s?.source_revision) {
      setTab(s ? 0 : start)
      if (s) setId('')
      setTerm('')
      setFilter('')
    }
  }
  function review(k: string) {
    setId(k)
    setTab(3)
    setHistory('')
    setFilter('')
    setTerm('')
    setSource(undefined)
  }
  function inspect(ref: Ref) {
    setSource(ref)
    requestAnimationFrame(() => document.getElementById('ki-source')?.scrollIntoView({ block: 'nearest' }))
  }
  function showHistory(key: string) {
    run(async () =>
      setHistory(
        JSON.stringify(
          await call(
            'GET',
            path + '/feedback?source_revision=' + s?.source_revision + '&rule_id=' + encodeURIComponent(key),
          ),
          null,
          2,
        ),
      ),
    )
  }
  function submitReview(rule: Rule, form: HTMLFormElement, decision: string) {
    const data = Object.fromEntries(new FormData(form))
    const { explanation, ...changes } = data
    run(async () => {
      if (!reviewer.trim()) throw Error('Enter your reviewer ID above.')
      const edits = Object.fromEntries(Object.entries(changes).filter(([k, v]) => rule[k as keyof Rule] !== v))
      if (decision !== 'edit' && Object.keys(edits).length)
        throw Error('Save your edits first. They require a fresh review.')
      await update('/business-rules/' + rule.rule_id + '/review', {
        ...scope,
        reviewer_id: reviewer,
        version: rule.version,
        decision,
        explanation,
        changes: edits,
      })
      form.reset()
    })
  }
  function search() {
    run(async () => {
      const modes = tab === 6 ? ['hybrid'] : ['bm25', 'semantic', 'hybrid']
      const entries = await Promise.all(
        modes.map(
          async (mode) =>
            [
              mode,
              await call<Result>('POST', path + '/knowledge/' + (tab === 6 ? 'ask' : 'search'), {
                ...scope,
                mode,
                query,
                approved_only: approved,
                document_types: kind ? [kind] : [],
              }),
            ] as const,
        ),
      )
      setResults(Object.fromEntries(entries))
    })
  }
  useEffect(() => {
    let stop = false
    if (!USE_FIXTURES)
      call<State>('GET', path + '/analysis').then(
        (x) => !stop && take(x),
        () => {}, // nothing saved under this name yet: the screen offers to make it
      )
    return () => {
      stop = true
    }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps
  if (USE_FIXTURES) return <p className="p-8">Knowledge needs the live API. Disable fixture mode to continue.</p>
  return (
    <div className="ki p-4 md:p-7 max-w-[1500px] mx-auto space-y-5">
      <div className="flex flex-wrap justify-between gap-3">
        <div>
          <h1 className="font-display text-3xl font-bold">Knowledge workspace</h1>
        </div>
        <label>
          Reviewer ID
          <input placeholder="Self-reported name" readOnly={!!me.id} value={reviewer} onChange={(e) => setReviewer(e.target.value)} />
        </label>
      </div>
      <fieldset disabled={busy} className="min-w-0 space-y-4">
        <Panel>
          <div className="p-4 flex flex-wrap gap-3 items-end">
            <label>
              Project ID
              <input
                value={project}
                onChange={(e) => {
                  setProject(e.target.value)
                  setState(undefined)
                }}
              />
            </label>
            <Button variant="secondary" disabled={!project} onClick={() => run(() => update('/analysis'))}>
              Open saved
            </Button>
            <label className="flex-1">
              COBOL and copybooks
              <input type="file" multiple onChange={(e) => setFiles(Array.from(e.target.files || []))} />
            </label>
            <Button
              disabled={!project}
              onClick={() =>
                run(async () => {
                  if (!files.length && project !== store.currentId)
                    throw Error('Select source files or use the current module ID.')
                  if (new Set(files.map((f) => f.name)).size !== files.length)
                    throw Error('File names must be unique.')
                  await update('/analyze', {
                    files: files.length
                      ? Object.fromEntries(await Promise.all(files.map(async (f) => [f.name, await f.text()])))
                      : null,
                    reviewer_id: reviewer || 'local',
                  })
                })
              }
            >
              {files.length ? 'Analyze files' : 'Analyze ' + store.currentId}
            </Button>
          </div>
          <p className="px-4 pb-3 text-muted text-sm">
            Use a unique project ID for each application. Changing the source starts a new review and preserves
            history. Uploads stay local to your server.
          </p>
        </Panel>
        {busy && <progress className="w-full" aria-label="Working" />}
        {!s && !busy && (
          <Samples
            open={(x) =>
              run(async () => {
                setProject(x.project_id)
                take(await call<State>('POST', `/api/samples/${x.domain}/load`, { reviewer_id: reviewer || 'local' }))
              })
            }
          />
        )}
        {s?.project_id.startsWith('SAMPLE-') && (
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <span>This company and its policies are made up.</span>
            <Button variant="secondary" onClick={() => setState(undefined)}>
              Other sample companies
            </Button>
          </div>
        )}
        {error && (
          <div className="p-3 bg-fail-bg text-fail" role="alert">
            {error}{' '}
            <Button variant="secondary" onClick={() => run(() => update('/analysis'))}>
              Reload project
            </Button>
          </div>
        )}
        {s && a && risk && (
          <>
            <div className="flex gap-3 items-center text-sm flex-wrap">
              <Chip tone="accent">
                {s.project_id} / {s.source_revision.slice(0, 10)}
              </Chip>
              <span>{s.integration}</span>
              <span>{s.audit}</span>
              <span>{s.notice}</span>
            </div>
            <div className="grid grid-cols-2 md:grid-cols-4 xl:grid-cols-8 border border-rule bg-surface">
              {Object.entries({
                'Total rules': s.rules.length,
                ...Object.fromEntries(statuses.map((k) => [label(k), count(k)])),
                'Missing links': a.unresolved_dependencies.length,
                'High risk modules': Object.values(risk.modules || {}).filter((m) => m.level === 'high').length,
                'Failed tests': s.failed_tests.length,
              }).map(([k, v]) => (
                <div className="px-3 py-2 border-r border-line" key={k}>
                  <div className="text-2xl font-bold tnum">{v}</div>
                  <div className="text-muted text-xs capitalize">{k}</div>
                </div>
              ))}
            </div>
            <div className="flex items-center gap-3 text-sm">
              <progress value={done} max={s.rules.length || 1} className="flex-1 h-2" />
              {done} of {s.rules.length} decided
            </div>
            <div className="flex overflow-x-auto border-b border-rule">
              {tabs.map((t, i) => (
                <button
                  className={
                    'px-3 py-2 whitespace-nowrap font-semibold text-sm ' +
                    (tab === i ? 'border-b-2 border-accent text-accent' : 'text-muted')
                  }
                  key={t}
                  onClick={() => {
                    setTab(i)
                    setHistory('')
                    setSource(undefined)
                    setResults({})
                  }}
                >
                  {t}
                </button>
              ))}
            </div>
            {tab === 0 && (
              <>
                <div className="grid lg:grid-cols-2 gap-4">
                  <Panel title="Domain & migration risk">
                    <div className="p-4 space-y-3">
                      <h2 className="text-xl font-bold">
                        {s.domain.label}{' '}
                        <Chip tone="neutral">
                          {s.domain.method} v{s.domain.model_version}
                        </Chip>
                      </h2>
                      {s.domain.warning}
                      <details>
                        <summary>Verify a training label</summary>
                        <form
                          className="space-y-2 py-3"
                          onSubmit={(e) => {
                            e.preventDefault()
                            if (!reviewer.trim()) {
                              setError('Enter your reviewer ID before labeling.')
                              return
                            }
                            const domain = new FormData(e.currentTarget).get('domain')
                            download(
                              project + '-label.json',
                              JSON.stringify(
                                [
                                  {
                                    ...scope,
                                    project_id: project,
                                    reviewer_id: reviewer,
                                    domain,
                                    verified: true,
                                    text: Object.values(s.files).join('\n'),
                                  },
                                ],
                                null,
                                2,
                              ),
                            )
                          }}
                        >
                          <label>
                            Confirmed domain
                            <select required name="domain" defaultValue="">
                              <option value="">Choose a verified label</option>
                              {[
                                'Banking',
                                'Payroll',
                                'Insurance',
                                'Inventory',
                                'Billing',
                                'General enterprise',
                              ].map((item) => (
                                <option key={item}>{item}</option>
                              ))}
                            </select>
                          </label>
                          <p className="text-sm">Includes source code. Keep the training file private.</p>
                          <button className="text-accent font-bold">Export verified example</button>
                        </form>
                      </details>
                      <div>
                        <strong className="text-3xl">{risk.score}</strong> / 100 · {risk.level} risk ·{' '}
                        {risk.method}
                      </div>
                      {Object.entries(risk.factors).map(([k, v]) => (
                        <div key={k} className="flex gap-2 items-center text-sm">
                          <span className="w-40">{label(k)}</span>
                          <meter min={0} max={30} value={v} className="flex-1" />
                          {v}
                        </div>
                      ))}
                      <p className="text-sm text-muted">{risk.explanation}</p>
                      {Object.entries(risk.modules || {}).map(([name, m]) => (
                        <button
                          key={name}
                          className="block text-accent"
                          onClick={() =>
                            inspect({ file_id: name, start_line: 1, end_line: s.files[name].split('\n').length })
                          }
                        >
                          {name} · {m.level} risk · {m.score}
                        </button>
                      ))}
                    </div>
                  </Panel>
                  <Panel title="Code intelligence">
                    <div className="grid grid-cols-2 gap-2 p-4 text-sm">
                      {Object.entries(a.metrics).map(([k, v]) => (
                        <div key={k}>
                          {label(k)} <strong>{v}</strong>
                        </div>
                      ))}
                    </div>
                    <div className="p-4 flex gap-2 flex-wrap">
                      {Object.entries(s.files).map(([f, v]) => (
                        <Button
                          key={f}
                          variant="secondary"
                          onClick={() => inspect({ file_id: f, start_line: 1, end_line: v.split('\n').length })}
                        >
                          {f}
                        </Button>
                      ))}
                    </div>
                  </Panel>
                </div>
                <Panel title="Unresolved dependencies & syntax">
                  <div className="p-4 space-y-2">
                    {a.cycle.length > 0 && <p>Cycle • {a.cycle.join(' → ')}</p>}
                    {a.unresolved_dependencies.map((x, i) => (
                      <button className="text-fail mr-3" key={i} onClick={() => inspect(x.source_refs[0])}>
                        {x.name} · {location(x.source_refs[0])}
                      </button>
                    ))}
                    {a.unsupported_constructs.map((x, i) => (
                      <pre key={i}>{x}</pre>
                    ))}
                    {!a.cycle.length &&
                      !a.unresolved_dependencies.length &&
                      !a.unsupported_constructs.length &&
                      'None detected'}
                  </div>
                </Panel>
              </>
            )}
            {tab === 1 && <Explorer s={s} inspect={inspect} review={review} />}
            {tab === 2 && (
              <>
                <Workflow s={s} inspect={inspect} review={review} />
                <Panel
                  title="Decision table & paths"
                  actions={<Button onClick={() => download(project + '.mmd', diagram(s))}>Export Mermaid</Button>}
                >
                  {!s.rules.length && <p className="p-4">No decisions or calculations extracted.</p>}
                  {s.rules.map((x) => (
                    <div key={x.rule_id} className="p-4 border-b border-line grid md:grid-cols-[1fr_2fr] gap-4">
                      <div>
                        <button className="font-bold text-accent" onClick={() => review(x.rule_id)}>
                          {x.rule_id} · {x.business_process}
                        </button>{' '}
                        <Chip tone="neutral">{label(x.review_status)}</Chip>
                        {x.guards?.map((g, i) => (
                          <p key={i}>
                            {g.condition} → {g.arm}
                          </p>
                        ))}
                        <pre>{x.condition || x.title}</pre>
                        <button onClick={() => inspect(x.source_refs[0])}>{location(x.source_refs[0])}</button>
                        <p className="text-muted text-sm">
                          {x.inputs.join(', ')} → {x.outputs.join(', ')} · {x.tests.length} tests
                        </p>
                      </div>
                      <div className="space-y-2">
                        {(x.arms?.length ? x.arms : [{ label: 'action', action: x.action }]).map((arm, i) => (
                          <div key={i} className="border-l-2 border-accent pl-3 bg-page p-2">
                            <strong>{arm.label} →</strong>
                            <pre>{arm.action || 'No explicit action'}</pre>
                          </div>
                        ))}
                      </div>
                    </div>
                  ))}
                </Panel>
                <Panel title="Data dictionary">
                  <div className="overflow-auto">
                    <table>
                      <thead>
                        <tr>
                          {['Entity / field', 'PIC', 'Type', 'Value', 'Source'].map((t) => (
                            <th key={t}>{t}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {a.nodes
                          .filter((n) => n.kind === 'variable')
                          .map((n) => (
                            <tr key={n.id}>
                              <td>{n.name}</td>
                              <td>{n.pic}</td>
                              <td>{n.data_type}</td>
                              <td>{n.value}</td>
                              <td>
                                <button onClick={() => inspect(n.source_refs[0])}>
                                  {location(n.source_refs[0])}
                                </button>
                              </td>
                            </tr>
                          ))}
                      </tbody>
                    </table>
                  </div>
                </Panel>
              </>
            )}
            {tab === 3 && (
              <>
                <div className="flex gap-2 flex-wrap">
                  <input placeholder="Find a rule" value={term} onChange={(e) => setTerm(e.target.value)} />
                  <select value={filter} aria-label="Status" onChange={(e) => setFilter(e.target.value)}>
                    <option value="">All decisions</option>
                    {statuses.map((k) => (
                      <option key={k} value={k}>
                        {label(k)}
                      </option>
                    ))}
                  </select>
                  <Button
                    variant="secondary"
                    onClick={() => run(() => update('/business-rules/extract?gemini=true', scope))}
                  >
                    Explain sample with Gemini
                  </Button>
                  <Button
                    variant="secondary"
                    onClick={() =>
                      run(async () =>
                        download(
                          'context.json',
                          JSON.stringify(
                            await call('GET', path + '/approved-context?source_revision=' + s.source_revision),
                            null,
                            2,
                          ),
                        ),
                      )
                    }
                  >
                    Export context
                  </Button>
                  <Button
                    variant="secondary"
                    onClick={() =>
                      run(async () =>
                        download('feedback.json', JSON.stringify(await call('GET', path + '/feedback'), null, 2)),
                      )
                    }
                  >
                    Export feedback
                  </Button>
                </div>
                <div className="grid lg:grid-cols-[280px_1fr] gap-4">
                  <div className="overflow-auto max-h-[65vh]">
                    {!selected?.length && 'No matching rules'}
                    {selected?.map((x) => (
                      <button
                        key={x.rule_id}
                        onClick={() => {
                          setId(x.rule_id)
                          setHistory('')
                        }}
                        className={
                          'block w-full border-b border-rule text-left p-3 ' +
                          (id === x.rule_id ? 'bg-tint' : 'bg-surface')
                        }
                      >
                        <strong>{x.rule_id}</strong> · {x.review_priority}{' '}
                        <Chip tone={x.review_status === 'approved' ? 'pass' : 'neutral'}>
                          {label(x.review_status)}
                        </Chip>
                        <div className="line-clamp-2 text-sm mt-1">{x.title}</div>
                      </button>
                    ))}
                  </div>
                  {!r || !selected?.includes(r) ? (
                    <p>Select a rule to inspect its source and record a decision.</p>
                  ) : (
                    <Panel
                      title={r.rule_id + ' / version ' + r.version}
                      actions={
                        <Button variant="secondary" onClick={() => showHistory(r.rule_id)}>
                          Version history
                        </Button>
                      }
                    >
                      <form
                        key={id + r.version + r.review_status}
                        className="p-4 space-y-3"
                        onSubmit={(e) => {
                          e.preventDefault()
                          submitReview(
                            r,
                            e.currentTarget,
                            ((e.nativeEvent as SubmitEvent).submitter as HTMLButtonElement).value,
                          )
                        }}
                      >
                        <p>
                          {r.evidence_status} · {risk.level} project risk ·{' '}
                          {r.reasons.join(' · ') || 'No priority flags'}
                        </p>
                        <p>Dependencies · {r.dependencies.join(', ') || 'None identified'}</p>
                        <div className="bg-page p-3">
                          {[...(r.callers ?? []), ...(r.guards ?? [])].map((g, i) => (
                            <p key={i}>
                              {g.condition} → {g.arm}
                            </p>
                          ))}
                          <strong>{location(r.source_refs[0])}</strong>
                          <pre>{snippet(s, r.source_refs[0])}</pre>
                        </div>
                        {!!r.constants?.length && (
                          <ul className="text-sm space-y-1">
                            {r.constants.map((c) => (
                              <li key={c.name}>
                                <span className="font-mono">{c.name}</span> is <strong className="tnum">{c.value}</strong>,
                                from {c.file_name}, line {c.line}
                              </li>
                            ))}
                          </ul>
                        )}
                        {(['description', 'business_process', 'condition', 'action', 'else_action'] as const).map(
                          (k) => (
                            <label key={k}>
                              {label(k)}
                              <textarea
                                rows={Math.min(8, r[k].split('\n').length + 1)}
                                name={k}
                                defaultValue={r[k]}
                              />
                            </label>
                          ),
                        )}
                        {r.notes?.map((n, i) => (
                          <p key={i}>
                            {n.actor} · {n.kind} · {n.text}
                          </p>
                        ))}
                        {r.mappings.map((m, i) => (
                          <p key={i}>
                            {m.target_file} · {m.start_line}–{m.end_line}
                          </p>
                        ))}
                        {r.tests.map((t) => (
                          <details key={t.test_id}>
                            <summary>
                              {t.test_id} · {t.comparison_status}
                            </summary>
                            <pre>{JSON.stringify(t.differences, null, 2)}</pre>
                          </details>
                        ))}
                        <label>
                          Decision reason, comment or scenario
                          <textarea name="explanation" required />
                        </label>
                        <div className="flex gap-2 flex-wrap">
                          {Object.entries({
                            edit: 'Save new version',
                            comment: 'Comment',
                            scenario: 'Add test scenario',
                            needs_clarification: 'Request clarification',
                            rejected: 'Reject',
                            approved: 'Approve',
                          }).map(([v, t]) => (
                            <button
                              key={v}
                              className={
                                'px-3 py-2 text-sm font-semibold rounded border border-rule ' +
                                (v === 'approved' ? 'bg-pass-bg text-pass' : v === 'rejected' ? 'text-fail' : '')
                              }
                              value={v}
                            >
                              {t}
                            </button>
                          ))}
                        </div>
                      </form>
                    </Panel>
                  )}
                </div>
              </>
            )}
            {tab === 4 && (
              <div className="grid lg:grid-cols-2 gap-4">
                <Panel title={doc ? 'Revise entry' : 'Add knowledge'}>
                  <form
                    key={doc?.id || 'new'}
                    className="p-4 space-y-3"
                    onSubmit={(e) => {
                      e.preventDefault()
                      const form = e.currentTarget
                      const d = Object.fromEntries(new FormData(form))
                      run(async () => {
                        if (!reviewer.trim()) throw Error('Enter your reviewer ID above.')
                        await update('/knowledge/ingest', {
                          ...scope,
                          ...d,
                          approved: d.approved === 'on',
                          reviewer_id: reviewer,
                          id: doc?.id,
                          version: doc?.version,
                        })
                        form.reset()
                      })
                    }}
                  >
                    <label>
                      Entry type
                      <select name="document_type" defaultValue={doc?.document_type}>
                        {[
                          'documentation',
                          'terminology',
                          'lesson',
                          'workflow',
                          'test_case',
                          ...(doc ? [] : ['business_rule']),
                        ].map((k) => (
                          <option key={k} value={k}>
                            {label(k)}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      Knowledge or missing rule
                      <textarea name="content" rows={5} required defaultValue={doc?.content} />
                    </label>
                    <label>
                      Evidence file
                      <select name="file_id" defaultValue={doc?.source_refs[0].file_id}>
                        {Object.keys(s.files).map((f) => (
                          <option key={f}>{f}</option>
                        ))}
                      </select>
                    </label>
                    <div className="flex gap-2">
                      {(['start_line', 'end_line'] as const).map((k) => (
                        <label key={k}>
                          {label(k)}
                          <input
                            name={k}
                            type="number"
                            min={1}
                            required
                            defaultValue={doc?.source_refs[0][k] || 1}
                          />
                        </label>
                      ))}
                    </div>
                    <label>
                      <input name="approved" type="checkbox" /> I verified this entry. New rules always require
                      review.
                    </label>
                    <button className="bg-accent text-surface p-2 rounded">Save entry</button>
                  </form>
                </Panel>
                <Panel
                  title="Repository"
                  actions={
                    <Button variant="secondary" onClick={() => run(() => update('/knowledge/index', scope))}>
                      Reindex
                    </Button>
                  }
                >
                  <div className="p-4 space-y-3">
                    <Button variant="secondary" onClick={() => setDoc(undefined)}>
                      New entry
                    </Button>
                    {!s.documents.length && !count('approved') && <p>No entries yet.</p>}
                    {s.rules
                      .filter((x) => x.review_status === 'approved')
                      .map((x) => (
                        <button
                          className="block text-left text-accent"
                          key={x.rule_id}
                          onClick={() => review(x.rule_id)}
                        >
                          {x.rule_id} · {x.description}
                        </button>
                      ))}
                    {s.documents.map((d) => (
                      <div className="border-t border-line py-3" key={d.id}>
                        <Chip tone="neutral">
                          {d.document_type} v{d.version} · {d.approval_status}
                        </Chip>
                        <pre>{d.content}</pre>
                        <button onClick={() => inspect(d.source_refs[0])}>{location(d.source_refs[0])}</button>
                        {!d.external && !d.policy && (
                          <div className="flex gap-2">
                            <Button onClick={() => setDoc(d)}>Edit</Button>
                            <Button variant="secondary" onClick={() => showHistory(d.id)}>
                              History
                            </Button>
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </Panel>
              </div>
            )}
            {tab >= 5 && (
              <>
                <div className="flex gap-3 flex-wrap items-center">
                  <input
                    className="flex-1"
                    value={query}
                    placeholder={tab === 6 ? 'Ask about the program or reviewed changes' : 'Identifier or concept'}
                    onChange={(e) => setQuery(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' && query.trim()) search()
                    }}
                  />
                  <select aria-label="Content type" value={kind} onChange={(e) => setKind(e.target.value)}>
                    <option value="">All evidence</option>
                    {[
                      'source',
                      'copybook',
                      'business_rule',
                      'engineer_correction',
                      ...new Set(s.documents.map((d) => d.document_type)),
                    ].map((k) => (
                      <option key={k}>{k}</option>
                    ))}
                  </select>
                  <label>
                    <input type="checkbox" checked={approved} onChange={(e) => setApproved(e.target.checked)} />{' '}
                    Approved only
                  </label>
                  <Button disabled={!query.trim()} onClick={search}>
                    {tab === 6 ? 'Ask' : 'Compare results'}
                  </Button>
                </div>
                <div className={'grid gap-3 ' + (tab === 5 ? 'lg:grid-cols-3' : '')}>
                  {Object.entries(results).map(([mode, res]) => (
                    <Panel key={mode} title={mode.toUpperCase()}>
                      <div className="p-4 space-y-3">
                        <p className="text-sm text-muted">{res.warnings.join(' ')}</p>
                        {res.answer && <pre className="bg-tint p-3">{res.answer}</pre>}
                        {!res.results.length && 'No evidence found'}
                        {res.results.map((h) => (
                          <div className="border-t border-rule pt-3" key={h.chunk_id}>
                            <strong>
                              #{h.rank} · {h.document_type}
                            </strong>{' '}
                            <Chip tone="neutral">{h.approval_status || 'source'}</Chip>
                            <pre>{h.content.slice(0, 600)}</pre>
                            <button className="text-accent" onClick={() => inspect(h.source_refs[0])}>
                              {location(h.source_refs[0])}
                            </button>
                            {h.rule_id && (
                              <button className="ml-2 font-bold" onClick={() => review(h.rule_id!)}>
                                {h.rule_id}
                              </button>
                            )}
                            <p className="text-xs text-muted">
                              BM25 {h.bm25.toFixed(2)} · cosine {h.cosine.toFixed(3)}
                            </p>
                          </div>
                        ))}
                      </div>
                    </Panel>
                  ))}
                </div>
              </>
            )}
            {tab === 7 && (
              <Policies
                s={s}
                sample={s.project_id.startsWith('SAMPLE-')}
                review={review}
                inspect={inspect}
                loadRevisions={() =>
                  run(async () =>
                    take(
                      await call<State>('POST', `/api/samples/${s.project_id.slice(7).toLowerCase()}/load`, {
                        reviewer_id: reviewer || 'local',
                        revisions: true,
                      }),
                    ),
                  )
                }
                add={(f) =>
                  run(async () => {
                    if (!reviewer.trim()) throw Error('Enter your reviewer ID above.')
                    await update('/policies', { ...scope, reviewer_id: reviewer, name: f.name, content: await f.text() })
                  })
                }
                decide={(c, decision, reason) =>
                  run(async () => {
                    if (!reviewer.trim()) throw Error('Enter your reviewer ID above.')
                    await update('/policies/decide', { ...scope, reviewer_id: reviewer, check_id: c.check_id, decision, reason })
                  })
                }
              />
            )}
            {history && (
              <Panel title="Change history">
                <pre className="p-4">{history}</pre>
              </Panel>
            )}
            {source && (
              <div id="ki-source">
                <Panel
                  title={location(source)}
                  actions={
                    <Button variant="secondary" onClick={() => setSource(undefined)}>
                      Close
                    </Button>
                  }
                >
                  <pre className="p-4">{snippet(s, source)}</pre>
                </Panel>
              </div>
            )}
          </>
        )}
      </fieldset>
    </div>
  )
}
function snippet(s: State, ref: Ref) {
  return s.files[ref.file_id]
    .split('\n')
    .slice(ref.start_line - 1, ref.end_line)
    .map((l, i) => String(ref.start_line + i).padStart(4) + '  ' + l)
    .join('\n')
}
