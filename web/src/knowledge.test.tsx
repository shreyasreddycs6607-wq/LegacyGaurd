import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import Policies from './knowledge/Policies'
import type { PolicyCheck, State } from './knowledge/types'

const check: PolicyCheck = {
  check_id: 'v2.md:MIN-CREDIT-SCORE', label: 'Lowest credit score', name: 'MIN-CREDIT-SCORE', code_value: '700', policy_value: '720', document: 'v2.md', policy_version: '2.0', policy_status: 'proposed',
  code_ref: { file_id: 'BANKCONST.cpy', start_line: 6, end_line: 6 }, effective_date: '2027-04-01', status: 'PROPOSED_POLICY_CHANGE', rule_ids: ['BR-019'], decision: null,
}
const show = (checks: PolicyCheck[], sample = true) => {
  const s = { documents: [{ policy: { status: 'approved' } }], policy_checks: checks, undocumented_limits: [], rules: [] } as unknown as State
  const none = () => {}
  return renderToStaticMarkup(<Policies s={s} sample={sample} loadRevisions={none} add={none} decide={none} review={none} inspect={none} />)
}

describe('policies', () => {
  it('shows both numbers, where the code has its own, and asks for a decision', () => {
    const out = show([check])
    for (const t of ['700', '720', 'BANKCONST.cpy, line 6', 'BR-019', 'Proposed change', 'Save decision']) expect(out).toContain(t)
  })
  it('shows a decision instead of the form, and keeps a match out of the differences', () => {
    const out = show([{ ...check, decision: { decision: 'preserve', reason: 'Not in force', reviewer_id: 'Asha' } }, { ...check, check_id: 'x', status: 'MATCHED', policy_value: '700' }])
    expect(out).toContain('Asha: Not in force')
    expect(out).not.toContain('Save decision')
    expect(out).toContain('2 limits compared, 1 different')
  })
  it('offers the proposed policies for a sample only', () => {
    expect(show([])).toContain('Load the proposed policies')
    expect(show([], false)).not.toContain('Load the proposed policies')
  })
})
