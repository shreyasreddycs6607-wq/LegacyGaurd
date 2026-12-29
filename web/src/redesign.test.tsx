// The six sections, the five stages, and what the Dashboard and the review queue make of stored results.
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { LAB, SECTIONS, sectionOf } from './App'
import { overview } from './screens/Dashboard'
import { questions } from './knowledge/Ask'
import type { State } from './knowledge/types'
import { days, query } from './screens/Activity'
import { nextAction } from './screens/Projects'
import { toReview } from './screens/Reviews'
import { size } from './screens/Settings'
import type { Pipeline, Project, ProjectRow } from './screens/modernize/client'
import { HELP, STAGES, armsRun, partOf, stageOf, stageStates, verdict } from './screens/modernize/stages'

const app = readFileSync(join(__dirname, 'App.tsx'), 'utf8')
const metrics = (passed: number, total: number) => ({ total, passed, failed: total - passed, execution_errors: 0, blocked: 0, unsupported: 0, inconclusive: 0, pass_rate: null, rules: 0, rules_tested: 0, untested_rules: [], all_match: passed === total && total > 0 })
const project = (more: object = {}) => ({ project_id: 'P-1', name: 'Withdraw', kind: 'console', busy: false, files: [{ file_name: 'A.cbl', content: 'ONE\nTWO\nTHREE' }], revisions: [], conversion: null, suite: null, parity: null, approval: null, analysis: { unsupported: [], unresolved: [], warnings: [], dependencies: [] }, ...more }) as unknown as Project
const pipe = (status: string, current_stage: string | null = null, stages: object[] = []) => ({ pipeline_run_id: 'R', status, current_stage, stages, log: [] }) as unknown as Pipeline

describe('navigation', () => {
  it('has seven sections, the activity log last', () => expect(SECTIONS.map((s) => s.label)).toEqual(['Dashboard', 'Projects', 'Modernize', 'Knowledge', 'Reports', 'Settings', 'Activity']))
  it('still answers every address from before the redesign', () => {
    for (const to of ['/analysis', '/generate', '/review', '/parity', '/trace', '/report', '/portfolio', '/knowledge', '/translate', '/modernize', '/modernize/:id', '/modernize/:id/:tab']) expect(app).toContain(`path="${to}"`)
  })
  it('has a route for every link it shows, and knows its section', () => {
    for (const to of [...SECTIONS.flatMap((s) => [s.to, ...s.pages.map((p) => p.to)]), ...LAB.map(([to]) => to)]) { expect(app).toContain(`path="${to}"`); expect(sectionOf(to)).not.toBeNull() }
    expect(sectionOf('/modernize/P-1/code')?.label).toBe('Modernize')
    expect(sectionOf('/parity')?.label).toBe('Modernize')
    expect(sectionOf('/knowledge/review')?.label).toBe('Knowledge')
    expect(sectionOf('/nowhere')).toBeNull()
  })
})

describe('the five stages', () => {
  it('are five, and every part has one place', () => {
    expect(STAGES).toHaveLength(5)
    const tabs = STAGES.flatMap((s) => s.parts.map((p) => p.tab))
    expect(new Set(tabs).size).toBe(tabs.length)
    for (const old of ['source', 'rules', 'code', 'tests', 'comparison', 'failures', 'approval', 'documents', 'traceability', 'history']) expect(partOf(old)?.tab).toBe(old)
  })
  it('sends every pause to a part that exists', () => { for (const h of Object.values(HELP)) expect(h.tab === '' || !!stageOf(h.tab)).toBe(true) })
  it('never calls a project verified without a decision and matching tests', () => {
    expect(verdict({ status: 'completed', approved: false, metrics: metrics(5, 5), stopped: false }).tone).not.toBe('pass')
    expect(verdict({ status: 'completed', approved: true, metrics: metrics(5, 5), stopped: false }).text).toMatch(/executed test scope/)
    expect(verdict({ status: 'completed', approved: true, metrics: metrics(4, 5), stopped: false }).tone).not.toBe('pass')
    expect(verdict({ status: 'idle', approved: false, metrics: null, stopped: false }).tone).not.toBe('pass')
  })
  it('counts only outcomes that a run left a trace of', () => {
    const c = armsRun([{ id: 'B1', line: 3, condition: 'X > 1', arms: [{ id: 'B1.true', start: 4, end: 5 }, { id: 'B1.false', start: 7, end: 7 }, { id: 'B1.none', start: null, end: null }] }] as Parameters<typeof armsRun>[0], [[3, 4]])
    expect([c.ran, c.of]).toEqual([1, 2])
    expect(c.rows[0].arms.map((a) => a.state)).toEqual(['ran', 'missed', 'unseen'])
  })
})

describe('what comes next', () => {
  it('names what is missing before anything else', () => expect(nextAction(project({ analysis: { unsupported: [], unresolved: ['COPYA'], warnings: [], dependencies: [] } }), pipe('idle')).tab).toBe('source'))
  it('goes to the part the pipeline waits for', () => expect(nextAction(project(), pipe('waiting', 'approval')).tab).toBe(HELP.approval.tab))
  it('goes on with the pipeline once something was decided', () => {
    const run = pipe('waiting', 'review', [{ id: 'review', status: 'stale' }])
    expect(nextAction(project(), run)).toEqual({ label: 'Continue the pipeline', tab: '' })
    expect(verdict({ status: 'waiting', moved: true, approved: false, metrics: null }).text).toBe('In progress')
  })
  it('puts failed tests before a waiting decision', () => expect(verdict({ status: 'waiting', approved: false, metrics: metrics(3, 5) }).tone).toBe('fail'))
  it('has a state for every stage', () => expect(Object.keys(stageStates(project(), pipe('idle')))).toHaveLength(5))
})

describe('the Dashboard', () => {
  const row = (more: object) => ({ project_id: 'P', name: 'N', status: 'idle', current_stage: null, stages: {}, metrics: null, busy: false, approved: false, updated_at: '', ...more }) as unknown as ProjectRow
  it('counts nothing that was not measured', () => expect(JSON.stringify(overview([]))).not.toMatch(/[1-9]/))
  it('counts failed tests of all projects', () => expect(JSON.stringify(overview([row({ metrics: metrics(3, 5) }), row({ metrics: metrics(2, 2) })]))).toContain('2'))
})

describe('the review queue', () => {
  const facts = (more: object = {}) => ({ p: project(), run: pipe('idle'), rules: { rules: [], editable: true, knowledge_project: null }, versions: [], parity: { result: null, history: [], regression: null }, know: null, ...more }) as unknown as Parameters<typeof toReview>[0]
  const rule = (review_status: string) => ({ rule_id: 'BR-1', version: 1, title: 'Limit', description: '', condition: 'X > 1', action: 'STOP', else_action: '', review_status, reviewer_id: null, source_refs: [{ file_name: 'A.cbl', start_line: 2, end_line: 2 }] })
  it('is empty when nothing waits', () => expect(toReview(facts())).toEqual([]))
  it('lists open rules with their source line, and leaves decided ones out', () => {
    const x = toReview(facts({ rules: { rules: [rule('pending'), { ...rule('approved'), rule_id: 'BR-2' }], editable: true, knowledge_project: null } }))
    expect(x.map((i) => i.rule)).toEqual(['BR-1'])
    expect(x[0].evidence).toContain('TWO')
    expect(x[0].evidence).not.toContain('THREE')
  })
  it('lists missing files, proposals and the final decision', () => {
    const x = toReview(facts({ p: project({ analysis: { unsupported: ['EXEC SQL'], unresolved: ['COPYA'], warnings: [], dependencies: [] } }), run: pipe('waiting', 'approval'), versions: [{ version: 2, state: 'proposed', parent_version: 1, notes: [], warnings: [] }] }))
    expect(x.map((i) => i.kind).sort()).toEqual(['final', 'missing', 'missing', 'repair'])
  })
  it('lists failed tests only from a comparison that is up to date', () => {
    const t = { test_id: 'T1', comparison_status: 'failed', differences: [{ line: 1, expected: 'A', actual: 'B' }], python_execution: { stderr: '' } }
    const r = (stale: string[]) => ({ result: { stale, tests: [t], metrics: metrics(0, 1), basis: { conversion: 1 } }, history: [], regression: null })
    expect(toReview(facts({ parity: r([]) })).map((i) => i.kind)).toEqual(['failure'])
    expect(toReview(facts({ parity: r(['source']) }))).toEqual([])
  })
})

it('asks only about what is stored', () => {
  const s = (failed_tests: object[]) => ({ rules: [], failed_tests }) as unknown as State
  expect(questions(s([]))).not.toContain('Which rules failed parity?')
  expect(questions(s([{}]))).toContain('Which rules failed parity?')
})
it('writes sizes for people', () => expect([size(12), size(2048), size(5 * 1024 ** 2)]).toEqual(['12 bytes', '2 KB', '5.0 MB']))

describe('the activity log', () => {
  it('asks for whole days of the reader', () => {
    const q = query({ who: 'REV001', action: '', text: ' BR-1 ', from: '2026-12-29', to: '2026-12-29' })
    expect([q.get('who'), q.get('text'), q.has('action')]).toEqual(['REV001', 'BR-1', false])
    expect(+new Date(q.get('until')!) - +new Date(q.get('since')!)).toBe(24 * 3600 * 1000)
  })
  it('groups lines by day', () => {
    const line = (seq: number, at: string) => ({ seq, at, who: 'REV001', action: 'x', place: '', details: '', outcome: 'Done' })
    expect(days([line(3, '2026-12-29T12:00:00+00:00'), line(2, '2026-12-29T11:00:00+00:00'), line(1, '2026-12-20T11:00:00+00:00')]).map((d) => d.rows.length)).toEqual([2, 1])
  })
})
