import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { answer, flow, parts, plain, question, summary, words } from './knowledge/plain'
import type { Rule, State } from './knowledge/types'
import Workflow from './knowledge/Workflow'

const at = (line: number, end = line, file = 'BANKMAIN.cbl') => [{ file_id: file, start_line: line, end_line: end }]
const rule = (more: Partial<Rule>) => ({ rule_id: 'BR-001', condition: 'SERVICE-CODE', source_refs: at(3, 8), ...more }) as Rule
const s = {
  files: { 'BANKMAIN.cbl': ['0000-MAIN.', 'ACCEPT SERVICE-CODE', 'EVALUATE SERVICE-CODE', 'WHEN "L"', 'CALL "LOANELIG"', 'WHEN OTHER', 'DISPLAY "UNKNOWN"', 'END-EVALUATE', 'GOBACK.'].join('\n') },
  rules: [rule({ node_id: 'd', arms: [{ label: '"L"', action: '', start_line: 5, end_line: 5 }, { label: 'OTHER', action: '', start_line: 7, end_line: 7 }] })],
  static_analysis: {
    dependencies: [],
    nodes: [
      { id: 'v', kind: 'variable', name: 'SERVICE-CODE', pic: 'X', source_refs: at(1) },
      { id: 'p', kind: 'paragraph', name: '0000-MAIN', program_id: 'BANKMAIN', source_refs: at(1, 9) },
      { id: 'a', kind: 'statement', name: 'ACCEPT SERVICE-CODE', verb: 'ACCEPT', parent: 'p', source_refs: at(2) },
      { id: 'e', kind: 'statement', name: 'EVALUATE SERVICE-CODE', verb: 'EVALUATE', parent: 'p', source_refs: at(3) },
      { id: 'c', kind: 'reference', name: 'CALL "LOANELIG"', parent: 'p', source_refs: at(5) },
      { id: 's', kind: 'statement', name: 'DISPLAY "UNKNOWN"', verb: 'DISPLAY', parent: 'p', source_refs: at(7) },
      { id: 'g', kind: 'statement', name: 'GOBACK.', verb: 'GOBACK', parent: 'p', source_refs: at(9) },
      { id: 'd', kind: 'decision', name: 'SERVICE-CODE', verb: 'EVALUATE', parent: 'p', source_refs: at(3, 8) },
      { id: 'l', kind: 'paragraph', name: '0000-MAIN', program_id: 'LOANELIG', source_refs: at(1, 2, 'LOANELIG.cbl') },
      { id: 'm', kind: 'statement', name: 'GOBACK.', verb: 'GOBACK', parent: 'l', source_refs: at(2, 2, 'LOANELIG.cbl') },
    ],
  },
} as unknown as State

describe('plain words for COBOL', () => {
  it('says what common statements do', () => {
    expect(plain('ACCEPT SERVICE-CODE')).toBe('Read the service code from the input')
    expect(plain('MOVE "LOW-CREDIT" TO REJECTION-REASON')).toBe('Set rejection reason to "LOW-CREDIT"')
    expect(plain('PERFORM 2000-CHECK-ELIGIBILITY')).toBe('Do the part "check eligibility", then come back here')
    expect(plain('CALL "LOANELIG"')).toBe('Run the program LOANELIG, then come back here')
    expect(plain('GOBACK.')).toBe('The program ends here')
  })
  it('shows the code itself when no pattern fits, and never guesses', () => {
    expect(plain('MOVE FUNCTION CURRENT-DATE TO COBOL-TS')).toBe('MOVE FUNCTION CURRENT-DATE TO COBOL-TS')
  })
  it('asks a decision as a question', () => {
    expect(question(rule({ condition: 'CREDIT-SCORE < MIN-CREDIT-SCORE' }), 'IF')).toBe('Is credit score less than min credit score?')
    expect(question(rule({ condition: 'KYC-STATUS NOT = "Y"' }), 'IF')).toBe('Is kyc status different from "Y"?')
    expect(question(rule({}), 'EVALUATE')).toBe('What is the service code?')
    expect([answer('then'), answer('else'), answer('OTHER', 'EVALUATE'), answer('"L"', 'EVALUATE')]).toEqual(['Yes', 'No', 'Anything else', '"L"'])
  })
  it('drops numbers and prefixes from names', () => {
    expect([words('1200-A-GET-DEFAULT-INT-RATE'), words('WS-TOTAL-INT'), words('IN-AGE')]).toEqual(['get default int rate', 'total int', 'age'])
  })
})

describe('process flow', () => {
  it('puts the steps of each answer under it, and links a called program', () => {
    const [bank] = parts(s)
    const steps = flow(s, bank)
    expect(steps.map((x) => x.id)).toEqual(['a', 'e', 'g'])
    expect(steps[1].arms.map((a) => a.steps.map((x) => x.id))).toEqual([['c'], ['s']])
    expect(steps[1].arms[0].steps[0].opens).toBe('l')
    expect(summary(steps)).toBe('This part has 4 steps and 1 decision. It reads service code. It can run LOANELIG.')
  })
  it('keeps a one-line decision from holding itself', () => {
    const one = structuredClone(s)
    one.rules[0].source_refs[0].end_line = 3
    one.rules[0].arms = [{ label: 'then', action: '', start_line: 3, end_line: 3 }]
    expect(flow(one, parts(one)[0])[1].arms[0].steps).toEqual([])
  })
  it('shows the words, the COBOL and the way to the next program', () => {
    const none = () => {}
    const out = renderToStaticMarkup(<Workflow s={s} inspect={none} review={none} />)
    for (const t of ['Read the service code from the input', 'line 2: ACCEPT SERVICE-CODE', 'What is the service code?', 'Open LOANELIG', 'Review rule BR-001']) expect(out).toContain(t)
  })
})
