import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'
import Privacy, { size, type Rules } from './screens/Privacy'

const rules: Rules = {
  mode: 'public_demo', modes: { public_demo: 'Only open-source code goes to the model.' }, destination: 'gemini', provider: 'Gemini', accounts: false, me: null, workspace_policy: null, note: 'Masking can miss a secret.',
  limits: { file_bytes: 1, upload_bytes: 1, unpacked_bytes: 1, files: 1 },
  requests: [{ at: '2026-12-28T10:00:00', project_id: 'P-1', task: 'translate', provider: 'Gemini', model: 'm', classification: 'unknown', decision: 'blocked', masked: { API_KEY: 2 }, characters: 0 }],
}
let shown = rules
vi.mock('./screens/modernize/parts', async (real) => ({ ...(await real<object>()), useLoad: () => ({ data: shown, err: null, reload: () => {} }) }))
const html = (r: Rules) => { shown = r; return renderToStaticMarkup(<MemoryRouter><Privacy /></MemoryRouter>) }

describe('privacy screen', () => {
  it('says which rules are in force, what was held back and what masking cannot do', () => {
    const out = html(rules)
    for (const t of ['Public demo', 'Kept here', '2 api key', 'Masking can miss a secret.', 'LG_ACCOUNTS=1']) expect(out).toContain(t)
    expect(out).not.toMatch(/guarantee|compliant|100% secure/i)
  })
  it('asks for a sign-in when workspaces are on', () => {
    const out = html({ ...rules, accounts: true })
    expect(out).toContain('Your private workspace')
    expect(out).toContain('type="password"')
    expect(out).not.toContain('LG_ACCOUNTS')
  })
  it('writes sizes in the right unit', () => {
    expect([size(512), size(2048), size(3 * 1024 * 1024)]).toEqual(['512 bytes', '2.0 KB', '3.0 MB'])
  })
})
