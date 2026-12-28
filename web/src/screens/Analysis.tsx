import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router'
import { api } from '../api'
import type { Focus } from '../CodeView'
import { useStore } from '../store'
import { Button, Chip, ErrorPanel, Panel, SkeletonRows, armLines, paragraphRisk } from '../ui'
import Split from './Split'

const DIRECTION: Record<string, string> = { INPUT: 'in', OUTPUT: 'out', 'I-O': 'in + out (rewritten)', EXTEND: 'out (append)' }

export default function AnalysisScreen() {
  const s = useStore()
  const nav = useNavigate()
  const [err, setErr] = useState<unknown>(null)
  const [busy, setBusy] = useState(false)
  const [focus, setFocus] = useState<Focus>(null)
  const go = (start: number | null, end: number | null) => start && setFocus({ start, end: end ?? start, nonce: Math.random() })

  const run = async (refresh = false) => {
    setBusy(true); setErr(null)
    try { s.setAnalysis(await api.analyze(refresh)) } catch (e) { setErr(e) } finally { setBusy(false) }
  }
  useEffect(() => { if (!s.analysis) run() }, [])

  const a = s.analysis
  const flagged = a ? a.paragraphs.filter((p) => !p.verified).length + a.branches.flatMap((b) => b.arms).filter((x) => !x.verified).length : 0
  return (
    <Split focus={focus}>
      <div className="flex items-center gap-3">
        <Button onClick={() => nav('/generate')} disabled={!a}>Next: Generate</Button>
        <Button variant="secondary" onClick={() => run(true)} disabled={busy}>{busy ? 'Analyzing…' : 'Re-run analysis'}</Button>
        {a?.model && <span className="text-sm text-muted">Structure from the parser. Rules from <span className="font-mono">{a.model}</span>.</span>}
      </div>
      <ErrorPanel error={err} onRetry={() => run(true)} />
      {a?.gemini_error && (
        <div className="border border-warn-border border-l-4 border-l-warn rounded-md bg-warn-bg px-4 py-3 text-sm">
          <b className="text-warn">Parser structure loaded.</b> Plain-English rules unavailable — showing parser lines only. ({a.gemini_error})
        </div>
      )}
      {a && flagged > 0 && <div className="text-sm"><Chip tone="warn">Unverified</Chip> {flagged} items where the model's line number did not match the source. The parser's lines are shown.</div>}

      <Panel title="Files">
        {!a ? <SkeletonRows rows={5} cols={5} /> : (
          <table className="data"><thead><tr><th>Key</th><th>Copybook</th><th>Record length</th><th>Organization</th><th>Direction</th><th>Purpose</th></tr></thead>
            <tbody>{a.files.map((f) => (
              <tr key={f.key}><td className="font-mono">{f.key}</td><td className="font-mono">{f.copybook}</td><td className="font-mono">{f.record_length}</td><td>{f.org}</td><td>{DIRECTION[f.mode] ?? f.mode}</td><td>{f.purpose}</td></tr>
            ))}</tbody></table>
        )}
      </Panel>

      <Panel title={a ? `Paragraphs (${a.paragraphs.length})` : 'Paragraphs'}>
        {!a ? <SkeletonRows rows={8} cols={3} /> : (
          <table className="data"><thead><tr><th>Paragraph</th><th>Lines</th><th>Purpose</th><th>Risk</th><th></th></tr></thead>
            <tbody>{a.paragraphs.map((p) => (
              <tr key={p.name} onClick={() => go(p.start, p.end)} className="cursor-pointer hover:bg-tint">
                <td className="font-mono whitespace-nowrap">{p.name}</td><td className="font-mono whitespace-nowrap">L{p.start}-{p.end}</td><td>{p.purpose}</td>
                <td>{a.gemini_error ? <span className="text-muted" title="The rules are unavailable, so there is nothing to check">-</span> : (() => { const r = paragraphRisk(p, a.branches); return r.level === 'Low' ? <Chip tone="pass">Low</Chip> : <Chip tone="warn" title={`${r.unverified} unverified arm(s)${p.verified ? '' : ', paragraph line claim unverified'}`}>Review</Chip> })()}</td>
                <td>{!p.verified && <Chip tone="warn">Unverified</Chip>}</td>
              </tr>
            ))}</tbody></table>
        )}
      </Panel>

      <Panel title={a ? `Branches (${a.branches.length}) and arms (${a.branches.reduce((n, b) => n + b.arms.length, 0)})` : 'Branches'}>
        {!a ? <SkeletonRows rows={10} cols={4} /> : (
          <table className="data"><thead><tr><th>Arm</th><th>Kind</th><th>Lines</th><th>Condition / rule</th><th></th></tr></thead>
            <tbody>{a.branches.flatMap((b) => [
              <tr key={b.id} onClick={() => go(b.line, b.line)} className="cursor-pointer hover:bg-tint bg-elevated">
                <td className="font-mono font-semibold">{b.id}</td><td>{b.kind}</td><td className="font-mono">L{b.line}</td><td className="font-mono">{b.condition}</td><td></td>
              </tr>,
              ...b.arms.map((x) => (
                <tr key={x.id} onClick={() => go(x.start, x.end)} className={x.start ? 'cursor-pointer hover:bg-tint' : ''}>
                  <td className="font-mono pl-6">{x.id}</td><td>{x.id.split('.')[1]}</td><td className="font-mono whitespace-nowrap">{armLines(x)}</td>
                  <td>{x.rule || <span className="text-muted">-</span>}{x.dead && <div className="text-sm mt-1"><Chip tone="warn">Dead code</Chip> <span className="text-muted">{x.dead}</span></div>}</td><td>{!x.verified && <Chip tone="warn">Unverified</Chip>}</td>
                </tr>
              )),
            ])}</tbody></table>
        )}
      </Panel>
    </Split>
  )
}
