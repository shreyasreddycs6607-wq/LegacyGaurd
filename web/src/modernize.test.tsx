import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'
import { nextMove } from './screens/modernize/build'
import { pickRows } from './screens/modernize/check'
import type { Metrics, Pipeline, TraceRow } from './screens/modernize/client'
import { Beside, DiffText, Figures, Markdown, Stale, Status, diffPlace, dots, share } from './screens/modernize/parts'
import Modernize, { Engines } from './screens/Modernize'

vi.mock('./store', () => ({ useStore: () => ({ modules: [], ai: 'Gemini' }) }))
const html = (el: React.ReactElement) => renderToStaticMarkup(el)
const none: Metrics = { total: 0, executed: 0, comparable: 0, passed: 0, failed: 0, execution_errors: 0, unsupported: 0, blocked: 0, inconclusive: 0, rules: 0, rules_tested: 0, untested_rules: [], parity_pct: null, execution_pct: null, rule_pct: null, all_match: false }

describe('figures', () => {
  it('never shows a missing or an almost full share as 100%', () => {
    expect(share(0, 0, null)).toBe('nothing to compare yet')
    expect(share(1999, 2000, 100)).toContain('100%')
    expect(share(1999, 2000, 99.95)).toBe('1999 of 2000 (99.9%)')
    expect(html(<Figures m={none} />)).not.toContain('%')
  })
  it('names what did not match', () => {
    const out = html(<Figures m={{ ...none, total: 5, comparable: 4, passed: 3, failed: 1, execution_errors: 1, parity_pct: 75 }} />)
    expect(out).toContain('3 of 4 (75%)')
    expect(out).toContain('1 differ, 1 stopped with an error')
  })
})

describe('statuses', () => {
  it.each([['passed', 'text-pass', 'Matches'], ['timed_out', 'text-fail', 'Out of time'], ['requires_review', 'text-warn', 'Needs an engineer'], ['stale', 'text-warn', 'Out of date']])('%s has its colour and words', (s, colour, text) => {
    const out = html(<Status of={s} />)
    expect(out).toContain(colour)
    expect(out).toContain(text)
  })
  it('says what changed, or nothing', () => {
    expect(html(<Stale what="The code is" changed={['the approved rules']} />)).toContain('The code is out of date: the approved rules changed since.')
    expect(html(<Stale what="The code is" changed={[]} />)).toBe('')
  })
})

describe('pipeline button', () => {
  const run = (over: Partial<Pipeline>): Pipeline => ({ pipeline_run_id: 'R', status: 'waiting', current_stage: 'review', log: [], history: [], stages: [{ id: 'review', title: 'Review', by: '', status: 'requires_review', detail: 'Decide on BR-001.', started_at: null, finished_at: null }], ...over })
  it('starts, waits, retries and goes on', () => {
    expect(nextMove(run({ pipeline_run_id: null })).label).toBe('Start the pipeline')
    expect(nextMove(run({}))).toEqual({ label: 'Go on', waits: 'Decide on BR-001.' })
    expect(nextMove(run({ status: 'failed' }))).toEqual({ label: 'Try "Review" again', from: 'review' })
    expect(nextMove(run({ status: 'interrupted' })).label).toBe('Go on')
  })
})

describe('evidence', () => {
  const row = (over: Partial<TraceRow>): TraceRow => ({ source_file: 'A.cbl', source_lines: '1-2', start: 1, rule_id: 'BR-001', rule_version: 1, rule_title: 'Balance', review_status: 'approved', reviewer: 'Asha', target_lines: '3-4', mapping: '', outcomes_tested: '', tests: ['TC-001'], result: '1 of 1 match', tone: 'pass', approval: 'none', ...over })
  const rows = [row({ start: 9, rule_id: 'BR-002', tone: 'fail', result: '0 of 1 match' }), row({}), row({ start: 5, rule_id: null, rule_title: 'No rule', tests: [], target_lines: null, review_status: 'no rule', tone: 'none' })]
  it('searches, filters and orders the matrix', () => {
    expect(pickRows(rows, '', '', 'start').map((r) => r.start)).toEqual([1, 5, 9])
    expect(pickRows(rows, 'asha br-002', '', 'start')).toHaveLength(1)
    expect(['failed', 'untested', 'unapproved', 'unmapped'].map((f) => pickRows(rows, '', f, 'start')[0].start)).toEqual([9, 5, 5, 5])
    expect(pickRows(rows, '', '', 'rule_id').map((r) => r.rule_id)).toEqual(['BR-001', 'BR-002', null])
  })
  it('marks only the lines that differ', () => {
    const out = html(<Beside left={'A\nB'} right={'A\nC'} />)
    expect(out.match(/bg-fail-bg/g)).toHaveLength(1)
    expect(html(<Beside left="A " right="A" exact={false} />)).not.toContain('bg-fail-bg')
    expect(diffPlace({ where: 'output', line: 2, field: 'BALANCE', expected: '', actual: '' })).toBe('output, line 2, BALANCE')
    expect(html(<DiffText text={'--- a\n+x\n-y'} />)).toContain('bg-pass-bg text-pass">+x')
  })
  it('shows spaces at the end of a line that differs', () => {
    expect(dots('A B  ')).toBe('A B··')
    expect(html(<Beside left={'A  \nC '} right={'A\nC '} />)).toContain('A··')
    expect(html(<Beside left={'C '} right={'C '} />)).not.toContain('·')
  })
  it('shows documents as text, never as HTML from them', () => {
    const out = html(<Markdown text={'# T\n\n**b** <img src=x>\n\n| a | b |\n| --- | --- |\n| 1 \\| 2 | <b>x</b> |\n\n- one\n- two\n\n```mermaid\nflowchart TD\n```'} />)
    expect(out).toContain('<td>1 | 2</td>')
    expect(out).toContain('&lt;img')
    expect(out).toContain('&lt;b&gt;x')
    expect(out).toContain('<b>b</b>')
    expect(out.match(/<li>/g)).toHaveLength(2)
    expect(out).toContain('Mermaid')
  })
})

describe('the screen', () => {
  it('opens with a way to start', () => {
    const out = html(<MemoryRouter><Modernize /></MemoryRouter>)
    expect(out).toContain('Use the withdrawal example')
    expect(out).not.toMatch(/guarantee|equivalent/i)
  })
  it('says when programs cannot run', () => {
    const tool = { ready: true, version: 'v', reason: '' }
    expect(html(<Engines r={{ cobol: { ready: false, version: null, reason: 'cobc is not installed.' }, python: tool, isolation: { safe: true, text: '' }, note: '' }} />)).toContain('Programs cannot run here. cobc is not installed.')
  })
})
