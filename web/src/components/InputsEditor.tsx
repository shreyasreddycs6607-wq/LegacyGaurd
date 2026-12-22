import { useState } from 'react'
import { ApiError, type TestCase } from '../api'
import { Button, ErrorPanel, Panel } from '../ui'

/** JSON editor for test inputs: {FILE: [records]}. Saving re-runs the test on GnuCOBOL. */
export default function InputsEditor({ title, initial, arms, withMeta, onSave, onCancel }: {
  title?: string; initial: TestCase['inputs']; arms?: string[]; withMeta?: boolean
  onSave: (inputs: TestCase['inputs'], arm: string, why: string) => Promise<unknown>; onCancel: () => void
}) {
  const [text, setText] = useState(() => JSON.stringify(initial, null, 2))
  const [arm, setArm] = useState('')
  const [why, setWhy] = useState('')
  const [err, setErr] = useState<unknown>(null)
  const [busy, setBusy] = useState(false)
  const save = async () => {
    setErr(null)
    let inputs: TestCase['inputs']
    try { inputs = JSON.parse(text) } catch (e) { setErr(new ApiError('invalid_input', `The inputs are not valid JSON: ${(e as Error).message}`)); return }
    setBusy(true)
    try { await onSave(inputs, arm, why) } catch (e) { setErr(e) } finally { setBusy(false) }
  }
  const body = (
    <div className="space-y-3">
      {withMeta && (
        <div className="grid grid-cols-[180px_1fr] gap-3">
          <label className="text-sm"><span className="block text-muted mb-1">Target arm (optional)</span>
            <select value={arm} onChange={(e) => setArm(e.target.value)} className="w-full h-8 border border-rule rounded-[4px] bg-surface px-2 font-mono text-[13px]">
              <option value="">none</option>{arms?.map((a) => <option key={a}>{a}</option>)}
            </select></label>
          <label className="text-sm"><span className="block text-muted mb-1">What this test checks</span>
            <input value={why} onChange={(e) => setWhy(e.target.value)} placeholder="e.g. Negative balance gives negative interest" className="w-full h-8 border border-rule rounded-[4px] px-2" /></label>
        </div>
      )}
      <label className="block text-sm"><span className="block text-muted mb-1">Input records by file, keyed by the file names on the Analysis screen. A file left out uses the sample data.</span>
        <textarea value={text} onChange={(e) => setText(e.target.value)} spellCheck={false} rows={14}
          className="w-full font-mono text-[13px] border border-rule rounded-[4px] p-2 bg-page" /></label>
      <ErrorPanel error={err} />
      <div className="flex gap-2">
        <Button onClick={save} disabled={busy}>{busy ? 'Running on GnuCOBOL…' : withMeta ? 'Add and run on GnuCOBOL' : 'Save and re-run on GnuCOBOL'}</Button>
        <Button variant="secondary" onClick={onCancel} disabled={busy}>Cancel</Button>
        <span className="text-sm text-muted self-center">GnuCOBOL produces the expected outputs. The test then waits for your decision.</span>
      </div>
    </div>
  )
  return title ? <Panel title={title}><div className="p-4">{body}</div></Panel> : body
}
