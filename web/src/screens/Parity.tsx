import { useState } from 'react'
import { useNavigate } from 'react-router'
import { api } from '../api'
import { useStore } from '../store'
import { Button, Empty, ErrorPanel, Panel, SkeletonRows } from '../ui'

const FILES = { correct: 'translations/cbact04c.py', bug: 'translations/cbact04c_bug.py' }

export default function Parity() {
  const s = useStore()
  const nav = useNavigate()
  const [tr, setTr] = useState<'correct' | 'bug'>(s.parity?.translation ?? 'correct')
  const [err, setErr] = useState<unknown>(null)
  const [busy, setBusy] = useState(false)
  const res = s.parity?.translation === tr ? s.parity : null

  const run = async (which = tr) => {
    setBusy(true); setErr(null)
    try { s.setParity(await api.parity(which)) } catch (e) { setErr(e) } finally { setBusy(false) }
  }

  return (
    <div className="px-10 py-8 space-y-5 max-w-6xl">
      <h1 className="text-4xl font-bold">Does the translation match?</h1>
      <Panel title="Run the accepted suite against a Python translation">
        <div className="p-3 flex items-center gap-4">
          <div className="flex border border-rule rounded-[4px] overflow-hidden">
            {(['correct', 'bug'] as const).map((k) => (
              <button key={k} onClick={() => { setTr(k); run(k) }}
                className={`px-3 py-1.5 text-sm ${tr === k ? 'bg-accent text-white' : 'bg-white hover:bg-page'}`}>
                {k === 'correct' ? 'Correct translation' : 'Translation with planted rounding bug'}
              </button>
            ))}
          </div>
          <span className="font-mono text-sm">{FILES[tr]}</span>
          <Button variant="secondary" onClick={() => run()} disabled={busy}>{busy ? 'Running…' : 'Re-run'}</Button>
        </div>
        <p className="px-3 pb-3 text-sm text-muted">
          {tr === 'correct' ? 'Uses Decimal with ROUND_DOWN, like COBOL COMPUTE without ROUNDED.' : 'Identical except one line: interest uses round(x, 2) instead of truncation. It still runs.'}
        </p>
      </Panel>
      <ErrorPanel error={err} onRetry={() => run()} />

      {busy && !res ? <Panel><SkeletonRows rows={3} cols={6} /></Panel> : !res ? (
        <Panel><Empty>Choose a translation to run the accepted tests against it.</Empty></Panel>
      ) : (
        <Panel title="Result">
          <div className={`px-5 py-4 flex items-center gap-5 border-b border-line border-l-4 ${res.tests_passed === res.tests_run ? 'border-l-pass bg-green-50' : 'border-l-fail bg-red-50'}`}>
            <span className={`font-mono text-4xl font-semibold tnum ${res.tests_passed === res.tests_run ? 'text-pass' : 'text-fail'}`}>{res.tests_passed}/{res.tests_run}</span>
            <div>
              <div className="font-semibold text-[17px]">{res.tests_passed === res.tests_run ? 'Every accepted test matches GnuCOBOL' : `${res.tests_run - res.tests_passed} accepted test${res.tests_run - res.tests_passed === 1 ? '' : 's'} found a difference`}</div>
              <div className="text-sm text-muted mt-0.5">{res.diffs.length} field differences. TRAN-ORIG-TS and TRAN-PROC-TS are masked.</div>
            </div>
          </div>
          {res.diffs.length === 0 ? <Empty>No differences on any accepted test.</Empty> : (
            <table className="data">
              <thead><tr><th>Test</th><th>File</th><th>Record</th><th>Field</th><th>Expected (GnuCOBOL)</th><th>Actual (Python)</th></tr></thead>
              <tbody>{res.diffs.map((d, i) => (
                <tr key={i}>
                  <td className="font-mono">{d.test_id}</td><td className="font-mono">{d.file}</td><td className="font-mono">{d.record ?? '-'}</td><td className="font-mono">{d.field}</td>
                  <td className="font-mono text-[15px]">{d.expected}</td>
                  <td className="font-mono text-[15px] bg-red-50 text-fail font-semibold border-l-2 border-fail">{d.actual}</td>
                </tr>
              ))}</tbody>
            </table>
          )}
          <div className="px-3 py-2 border-t border-line text-sm font-medium">Evidence within the tested inputs, not a guarantee of equivalence.</div>
        </Panel>
      )}
      <Button variant="secondary" onClick={() => nav('/report')}>Next: Report</Button>
    </div>
  )
}
