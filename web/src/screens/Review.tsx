import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router'
import { api, type Planted, type Record_, type TestCase } from '../api'
import InputsEditor from '../components/InputsEditor'
import type { Focus } from '../CodeView'
import { useStore } from '../store'
import { Button, Chip, Empty, ErrorPanel, Panel, SkeletonRows, armLines, lineClaims, onlyHere, paragraphsRun } from '../ui'
import Split from './Split'

export default function Review() {
  const s = useStore()
  const nav = useNavigate()
  const [tests, setTests] = useState<TestCase[] | null>(null)
  const [sel, setSel] = useState<string | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const [busy, setBusy] = useState(false)
  const [mode, setMode] = useState<null | 'edit' | 'new'>(null)

  const [planted, setPlanted] = useState<Record<string, Planted[]>>({})

  useEffect(() => { api.report().then((r) => setPlanted(r.cobol_mutation?.only ?? {})).catch(() => {}) }, [])
  const load = () => { setErr(null); api.tests().then((t) => { setTests(t); if (t.length && !sel) setSel(t[0].id) }).catch(setErr) }
  useEffect(load, [])
  useEffect(() => { if (s.analysis == null) api.analyze().then(s.setAnalysis).catch(() => {}) }, [])
  useEffect(() => { if (tests) { s.setAccepted(tests.filter((t) => t.decision === 'accepted').length); s.refreshCoverage() } }, [tests])

  const arms = useMemo(() => new Map((s.analysis?.branches ?? []).flatMap((b) => b.arms.map((a) => [a.id, { ...a, branch: b }] as const))), [s.analysis])
  const decide = async (id: string, d: 'accept' | 'reject') => {
    try { const t = await api.decide(id, d); setTests((ts) => ts!.map((x) => (x.id === id ? t : x))) } catch (e) { setErr(e) }
  }
  const upsert = (t: TestCase) => { setTests((ts) => ts!.some((x) => x.id === t.id) ? ts!.map((x) => (x.id === t.id ? t : x)) : [...ts!, t]); setSel(t.id); setMode(null) }
  // Every test's expected output comes from GnuCOBOL, so any test that ran is valid evidence.
  // Unverified only means the run missed the arm its author named.
  const acceptAllThatRan = async () => {
    setBusy(true)
    for (const t of tests ?? []) if (t.run && t.decision === 'pending') await decide(t.id, 'accept')
    setBusy(false)
  }
  const t = tests?.find((x) => x.id === sel)
  const arm = t ? arms.get(t.target_arm) : undefined
  const focus: Focus = arm?.start ? { start: arm.start, end: arm.end ?? arm.start } : arm ? { start: arm.branch.line, end: arm.branch.line } : null
  const src = t?.provenance.source
  const who = src === 'engineer' ? 'the engineer' : src === 'fault-injection' || src === 'layout' ? 'LegacyGuard' : t?.provenance.model && !t.provenance.model.startsWith('gemini') ? t.provenance.model : 'Gemini'
  const n = (d: string) => tests?.filter((x) => x.decision === d).length ?? 0

  return (
    <Split focus={focus} hit={t?.run?.lines_hit} executable={t?.run ? t.run.lines_hit : undefined}>
      <div className="flex flex-wrap items-center gap-3">
        <Button onClick={acceptAllThatRan} disabled={!tests?.length || busy} title="Accepts every pending test that has a GnuCOBOL run. Expected outputs always come from GnuCOBOL; Unverified only means the run missed the arm its author named.">Accept all that ran</Button>
        <span className="text-sm flex gap-4"><span><b className="font-mono text-pass">{n('accepted')}</b> accepted</span><span><b className="font-mono text-fail">{n('rejected')}</b> rejected</span><span><b className="font-mono">{n('pending')}</b> pending</span></span>
        <div className="flex-1" />
        <Button variant="secondary" onClick={() => setMode('new')} disabled={!tests}>Write a test</Button>
        <Button variant="secondary" onClick={() => nav('/parity')} disabled={!n('accepted')}>Next: Parity</Button>
        {!!tests?.length && !n('accepted') && <span className="basis-full text-sm text-muted">Accept at least one test to go on to Parity.</span>}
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
                <td>{x.rationale}{x.provenance.source === 'engineer' && <> <Chip tone="neutral">engineer</Chip></>}{x.provenance.source === 'fault-injection' && <> <Chip tone="neutral" title="Written by LegacyGuard, not Gemini: one input file is missing so its OPEN fails">fault injection</Chip></>}{x.provenance.source === 'layout' && <> <Chip tone="neutral" title="Written by LegacyGuard, not Gemini: boundary values for each field's PIC">layout</Chip></>}{!!x.edits && <> <Chip tone="neutral">edited</Chip></>}</td>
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
                : <><Chip tone="warn">Unverified</Chip> {who[0].toUpperCase() + who.slice(1)} claimed <span className="font-mono">{t.target_arm}</span>, but the run hit {t.run.arms_hit.length} other arms. Review before accepting.</>}
            </div>
            <Why t={t} arm={arm} who={who} paragraphs={s.analysis?.paragraphs ?? []} />
            {t.run && <Keep only={onlyHere(t, tests ?? [])} planted={planted[t.id] ?? []} />}
            <dl className="grid grid-cols-5 border border-line rounded-[4px] text-[13px]">
              {[['Model', t.provenance.model], ['Round', t.round], ['Run', t.run?.run_id], ['Job', t.provenance.job_id], ['Created', t.provenance.created_at]].map(([k, v], i) => (
                <div key={k as string} className={`px-3 py-1.5 ${i ? 'border-l border-line' : ''}`}><dt className="text-xs text-muted">{k}</dt><dd className="font-mono truncate">{v ?? '-'}</dd></div>
              ))}
            </dl>
            <h3 className="text-sm font-semibold">Inputs ({who === 'the engineer' ? 'written by an engineer' : src === 'layout' ? 'written by LegacyGuard, not Gemini' : who === 'LegacyGuard' ? 'fault injection by LegacyGuard' : `proposed by ${who}`}{t.edits ? `, edited ${t.edits} time${t.edits > 1 ? 's' : ''}` : ''})</h3>
            {mode === 'edit'
              ? <InputsEditor key={t.id} initial={t.inputs} onCancel={() => setMode(null)} onSave={(inputs) => api.edit(t.id, inputs).then(upsert)} />
              : Object.entries(t.inputs).map(([f, rows]) => <Records key={f} title={f} rows={rows} />)}
            <h3 className="text-sm font-semibold">Expected outputs (produced by GnuCOBOL{t.run ? `, rc ${t.run.rc}, ${t.run.duration_ms} ms` : ''})</h3>
            {!t.run ? <div className="text-sm text-muted">Not run yet.</div> : (
              <>
                {Object.entries(t.run.outputs).map(([f, rows]) => {
                  const cap = f === 'SCREENOUT' || f === 'EVENTS' ? 20 : 5
                  return rows.length
                  ? <Records key={f} title={rows.length > cap ? `${f} (first ${cap} of ${rows.length})` : f} rows={rows.slice(0, cap)} />
                  : <div key={f} className="text-sm font-mono">{f}: no records written</div>
                })}
                {t.run.stdout && <details className="text-sm"><summary className="cursor-pointer text-muted">Program output</summary><pre className="font-mono text-[13px] whitespace-pre-wrap bg-page border border-line p-2 max-h-48 overflow-auto">{t.run.stdout}</pre></details>}
              </>
            )}
          </div>
        </Panel>
      )}
    </Split>
  )
}

function Records({ title, rows }: { title: string; rows: Record_[] | string }) {
  if (rows === 'missing') return <div className="text-sm"><span className="font-mono font-semibold">{title}</span>: <Chip tone="warn">missing</Chip> <span className="text-muted">The file is not there when the program runs, so its OPEN fails.</span></div>
  if (typeof rows === 'string') return <div className="text-sm"><Chip tone="warn">I/O failure</Chip> <span className="font-mono font-semibold">{rows}</span> <span className="text-muted">This file operation returns an error status; everything else runs as usual. It is not compared with the Python translation, which has no file operations.</span></div>
  if (!rows?.length) return null
  const cols = [...new Set(rows.flatMap(Object.keys))] // a later screen step can fill in fields the first one left out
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

/** What the suite would lose without this test. */
export function Keep({ only, planted }: { only: ReturnType<typeof onlyHere>; planted: Planted[] }) {
  return (
    <div className="border border-line rounded-[4px] px-3 py-2 text-sm">
      <div className="text-xs text-muted mb-0.5">What only this test does</div>
      {!only.arms.length && !only.lines.length && !planted.length
        ? <span className="text-muted">Other tests reach every line and branch arm it reaches. It can still notice mistakes they miss, because its values differ.</span>
        : <ul className="space-y-1">
          {only.arms.length > 0 && <li>Reaches <b>{only.arms.length} branch arm{only.arms.length === 1 ? '' : 's'}</b> no other test reaches: <span className="font-mono">{only.arms.slice(0, 8).join(', ')}{only.arms.length > 8 ? ', …' : ''}</span></li>}
          {only.lines.length > 0 && <li>Runs <b>{only.lines.length} line{only.lines.length === 1 ? '' : 's'}</b> no other test runs, from <span className="font-mono">L{Math.min(...only.lines)}</span></li>}
          {planted.length > 0 && <li>Notices <b>{planted.length} planted bug{planted.length === 1 ? '' : 's'}</b> the other accepted tests missed: {planted.slice(0, 4).map((p) => <div key={`${p.line}${p.change}`} className="ml-4"><span className="font-mono">L{p.line}</span> {p.change}</div>)}{planted.length > 4 && <div className="ml-4 text-muted">and {planted.length - 4} more</div>}</li>}
        </ul>}
    </div>
  )
}

type ArmInfo = { id: string; start: number | null; end: number | null; rule: string; verified: boolean; branch: { kind: string; line: number; condition: string } }

/** Why this test exists: the branch it aims at (from the parser), the author's reason with every cited line
 *  checked against the parser, and what the GnuCOBOL run actually went through. */
function Why({ t, arm, who, paragraphs }: { t: TestCase; arm?: ArmInfo; who: string; paragraphs: { name: string; start: number; end: number }[] }) {
  const hit = t.run?.lines_hit ?? []
  const claims = lineClaims(t.rationale, arm, arm?.branch.line, hit)
  const ran = paragraphsRun(paragraphs, hit)
  const tone = { target: 'pass', reached: 'neutral', contradicted: 'fail' } as const
  const say = { target: 'in the targeted branch', reached: 'not the target, but the run reached it', contradicted: 'the parser contradicts this: not in the targeted branch, and the run never reached it' }
  return (
    <div className="border border-line rounded-[4px] divide-y divide-line text-sm">
      <div className="px-3 py-2">
        <div className="text-xs text-muted mb-0.5">Targeted branch (from the parser)</div>
        {arm ? <>
          {arm.branch.kind} at <span className="font-mono">L{arm.branch.line}</span> <span className="font-mono font-semibold">{arm.branch.condition}</span>, arm <span className="font-mono">{arm.id}</span> on <span className="font-mono">{armLines(arm)}</span>{arm.rule && <> : {arm.rule}</>}
          {!arm.verified && <div className="mt-1"><Chip tone="fail">Contradicted</Chip> The model's analysis placed this arm on a different line. The lines shown are the parser's.</div>}
        </> : <span className="text-muted">{t.target_arm ? `${t.target_arm} is not an arm the parser found.` : 'No target arm named.'}</span>}
      </div>
      <div className="px-3 py-2">
        <div className="text-xs text-muted mb-0.5">Why, according to {who}</div>
        <p className="text-[15px]">{t.rationale}</p>
        {claims.length > 0 && <ul className="mt-1.5 space-y-1">{claims.map((c) => (
          <li key={c.line} className="flex items-center gap-2"><Chip tone={tone[c.status]}>L{c.line}</Chip><span className={c.status === 'contradicted' ? 'text-fail' : 'text-muted'}>{say[c.status]}</span></li>
        ))}</ul>}
      </div>
      <div className="px-3 py-2">
        <div className="text-xs text-muted mb-0.5">What the GnuCOBOL run did</div>
        {!t.run ? <span className="text-muted">Not run yet.</span> : <>
          Hit <b className="font-mono">{hit.length}</b> lines (highlighted in the code) and <b className="font-mono">{t.run.arms_hit.length}</b> branch arms
          {arm && <>, {t.run.arms_hit.includes(arm.id) ? <b className="text-pass">including the target</b> : <b className="text-warn">not the target</b>}</>}.
          {ran.length > 0 && <div className="mt-1 text-muted">Paragraphs it ran, in source order: <span className="font-mono text-ink">{ran.join(', ')}</span></div>}
        </>}
      </div>
    </div>
  )
}
