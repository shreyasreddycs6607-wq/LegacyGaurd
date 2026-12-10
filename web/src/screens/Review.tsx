import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router'
import { ApiError, api, type Record_, type TestCase } from '../api'
import type { Focus } from '../CodeView'
import { useStore } from '../store'
import { Button, Chip, Empty, ErrorPanel, Panel, SkeletonRows, armLines } from '../ui'
import Split from './Split'

export default function Review() {
  const s = useStore()
  const nav = useNavigate()
  const [tests, setTests] = useState<TestCase[] | null>(null)
  const [sel, setSel] = useState<string | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const [busy, setBusy] = useState(false)
  const [mode, setMode] = useState<null | 'edit' | 'new'>(null)

  const load = () => { setErr(null); api.tests().then((t) => { setTests(t); if (t.length && !sel) setSel(t[0].id) }).catch(setErr) }
  useEffect(load, [])
  useEffect(() => { if (s.analysis == null) api.analyze().then(s.setAnalysis).catch(() => {}) }, [])
  useEffect(() => { if (tests) s.setAccepted(tests.filter((t) => t.decision === 'accepted').length) }, [tests])

  const arms = useMemo(() => new Map((s.analysis?.branches ?? []).flatMap((b) => b.arms.map((a) => [a.id, { ...a, branch: b }] as const))), [s.analysis])
  const decide = async (id: string, d: 'accept' | 'reject') => {
    try { const t = await api.decide(id, d); setTests((ts) => ts!.map((x) => (x.id === id ? t : x))) } catch (e) { setErr(e) }
  }
  const upsert = (t: TestCase) => { setTests((ts) => ts!.some((x) => x.id === t.id) ? ts!.map((x) => (x.id === t.id ? t : x)) : [...ts!, t]); setSel(t.id); setMode(null) }
  const acceptAllVerified = async () => {
    setBusy(true)
    for (const t of tests ?? []) if (t.status === 'verified' && t.decision !== 'accepted') await decide(t.id, 'accept')
    setBusy(false)
  }
  const t = tests?.find((x) => x.id === sel)
  const arm = t ? arms.get(t.target_arm) : undefined
  const focus: Focus = arm?.start ? { start: arm.start, end: arm.end ?? arm.start } : arm ? { start: arm.branch.line, end: arm.branch.line } : null
  const who = t?.provenance.source === 'engineer' ? 'the engineer' : 'Gemini'
  const n = (d: string) => tests?.filter((x) => x.decision === d).length ?? 0

  return (
    <Split focus={focus} hit={t?.run?.lines_hit} executable={t?.run ? t.run.lines_hit : undefined}>
      <div className="flex items-center gap-3">
        <Button onClick={acceptAllVerified} disabled={!tests?.length || busy}>Accept all verified</Button>
        <span className="text-sm flex gap-4"><span><b className="font-mono text-pass">{n('accepted')}</b> accepted</span><span><b className="font-mono text-fail">{n('rejected')}</b> rejected</span><span><b className="font-mono">{n('pending')}</b> pending</span></span>
        <div className="flex-1" />
        <Button variant="secondary" onClick={() => setMode('new')} disabled={!tests}>Write a test</Button>
        <Button variant="secondary" onClick={() => nav('/parity')} disabled={!n('accepted')}>Next: Parity</Button>
      </div>
      <ErrorPanel error={err} onRetry={load} />
      {mode === 'new' && (
        <InputsEditor key="new" title="Write a test" initial={t?.inputs ?? { TCATBALF: [{}] }} arms={[...arms.keys()]} withMeta
          onCancel={() => setMode(null)} onSave={(inputs, arm, why) => api.addTest(inputs, arm, why).then(upsert)} />
      )}

      <Panel title="Tests">
        {!tests ? <SkeletonRows rows={6} cols={5} /> : tests.length === 0 ? (
          <Empty>No tests yet. Run Generate first.</Empty>
        ) : (
          <table className="data">
            <thead><tr><th>Test</th><th>Target arm</th><th>Rationale</th><th className="w-28">Claim vs run</th><th className="w-44">Decision</th></tr></thead>
            <tbody>{tests.map((x) => (
              <tr key={x.id} onClick={() => setSel(x.id)} className={`cursor-pointer ${x.id === sel ? 'bg-tint' : 'hover:bg-page'}`}>
                <td className="font-mono">{x.id}</td>
                <td className="font-mono">{x.target_arm || <span className="text-muted">none</span>}</td>
                <td>{x.rationale}{x.provenance.source === 'engineer' && <> <Chip tone="neutral">engineer</Chip></>}{!!x.edits && <> <Chip tone="neutral">edited</Chip></>}</td>
                <td>{x.status === 'verified' ? <Chip tone="pass">Verified</Chip> : <Chip tone="warn" title="The run did not hit the claimed target arm">Unverified</Chip>}</td>
                <td onClick={(e) => e.stopPropagation()} className="whitespace-nowrap">
                  {x.decision === 'pending' ? (
                    <span className="flex gap-1"><Button variant="pass" onClick={() => decide(x.id, 'accept')}>Accept</Button><Button variant="danger" onClick={() => decide(x.id, 'reject')}>Reject</Button></span>
                  ) : (
                    <span className="flex gap-2 items-center">
                      <Chip tone={x.decision === 'accepted' ? 'pass' : 'fail'}>{x.decision}</Chip>
                      <button className="text-xs text-accent underline" onClick={() => decide(x.id, x.decision === 'accepted' ? 'reject' : 'accept')}>{x.decision === 'accepted' ? 'reject' : 'accept'}</button>
                    </span>
                  )}
                </td>
              </tr>
            ))}</tbody>
          </table>
        )}
      </Panel>

      {t && (
        <Panel title={<span><span className="font-mono">{t.id}</span> <span className="text-muted font-normal">targets</span> <span className="font-mono">{t.target_arm}</span></span>} actions={<>{t.sensitive && <Chip tone="warn" title="Inputs include card or account numbers">Sensitive</Chip>}{mode !== 'edit' && <Button variant="secondary" onClick={() => setMode('edit')}>Edit inputs</Button>}</>}>
          <div className="p-3 space-y-3">
            <div className="text-sm">
              {t.status === 'verified'
                ? <><Chip tone="pass">Verified</Chip> The GnuCOBOL run hit <span className="font-mono">{t.target_arm}</span>, as {who} claimed.</>
                : !t.run ? <><Chip tone="warn">Unverified</Chip> Not run on GnuCOBOL yet.</>
                : !t.target_arm ? <><Chip tone="warn">Unverified</Chip> No target arm was named. The run hit {t.run.arms_hit.length} arms. Review before accepting.</>
                : <><Chip tone="warn">Unverified</Chip> {who === 'Gemini' ? 'Gemini' : 'The engineer'} claimed <span className="font-mono">{t.target_arm}</span>, but the run hit {t.run.arms_hit.length} other arms. Review before accepting.</>}
            </div>
            {arm && <div className="text-sm">Target: {arm.branch.kind} at <span className="font-mono">L{arm.branch.line}</span> <span className="font-mono">{arm.branch.condition}</span>, arm <span className="font-mono">{armLines(arm)}</span>{arm.rule && <> - {arm.rule}</>}</div>}
            <dl className="grid grid-cols-5 border border-line rounded-[4px] text-[13px]">
              {[['Model', t.provenance.model], ['Round', t.round], ['Run', t.run?.run_id], ['Job', t.provenance.job_id], ['Created', t.provenance.created_at]].map(([k, v], i) => (
                <div key={k as string} className={`px-3 py-1.5 ${i ? 'border-l border-line' : ''}`}><dt className="text-xs text-muted">{k}</dt><dd className="font-mono truncate">{v ?? '-'}</dd></div>
              ))}
            </dl>
            <h3 className="text-sm font-semibold">Inputs ({who === 'Gemini' ? 'proposed by Gemini' : 'written by an engineer'}{t.edits ? `, edited ${t.edits} time${t.edits > 1 ? 's' : ''}` : ''})</h3>
            {mode === 'edit'
              ? <InputsEditor key={t.id} initial={t.inputs} onCancel={() => setMode(null)} onSave={(inputs) => api.edit(t.id, inputs).then(upsert)} />
              : Object.entries(t.inputs).map(([f, rows]) => <Records key={f} title={f} rows={rows} />)}
            <h3 className="text-sm font-semibold">Expected outputs (produced by GnuCOBOL{t.run ? `, rc ${t.run.rc}, ${t.run.duration_ms} ms` : ''})</h3>
            {!t.run ? <div className="text-sm text-muted">Not run yet.</div> : (
              <>
                {t.run.outputs.TRANSACT.length ? <Records title="TRANSACT" rows={t.run.outputs.TRANSACT} /> : <div className="text-sm font-mono">TRANSACT: no records written</div>}
                <Records title={`ACCTFILE (first 5 of ${t.run.outputs.ACCTFILE.length})`} rows={t.run.outputs.ACCTFILE.slice(0, 5)} />
                {t.run.stdout && <details className="text-sm"><summary className="cursor-pointer text-muted">Program output</summary><pre className="font-mono text-[13px] whitespace-pre-wrap bg-page border border-line p-2 max-h-48 overflow-auto">{t.run.stdout}</pre></details>}
              </>
            )}
          </div>
        </Panel>
      )}
    </Split>
  )
}

function Records({ title, rows }: { title: string; rows: Record_[] }) {
  if (!rows?.length) return null
  const cols = Object.keys(rows[0])
  return (
    <div>
      <div className="font-mono text-xs font-semibold mb-1">{title}</div>
      <div className="overflow-x-auto border border-line">
        <table className="data">
          <thead><tr>{cols.map((c) => <th key={c} className="font-mono">{c}</th>)}</tr></thead>
          <tbody>{rows.map((r, i) => <tr key={i}>{cols.map((c) => <td key={c} className={`font-mono whitespace-nowrap ${r[c] === '<masked>' ? 'text-muted italic' : ''}`}>{String(r[c] ?? '')}</td>)}</tr>)}</tbody>
        </table>
      </div>
    </div>
  )
}

/** JSON editor for test inputs: {FILE: [records]}. Saving re-runs the test on GnuCOBOL. */
function InputsEditor({ title, initial, arms, withMeta, onSave, onCancel }: {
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
      <label className="block text-sm"><span className="block text-muted mb-1">Input records by file (TCATBALF, XREFFILE, DISCGRP, ACCTFILE). A file left out uses the sample data.</span>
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
