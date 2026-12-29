import { useState } from 'react'
import { call } from '../api'
import { Button, Chip, Empty, ErrorPanel, Panel } from '../ui'
import { words } from '../screens/modernize/parts'
import type { Result, State } from './types'

/** Questions that fit what is stored about this program. */
export function questions(s: State) {
  const main = s.rules.find((r) => r.condition) ?? s.rules[0]
  const field = main?.inputs[0]
  return ['What does this program do?', ...(field ? [`What happens to ${field}?`] : []), 'Why is a request rejected?', 'How risky is this program?', ...(s.failed_tests.length ? ['Which rules failed parity?'] : []), 'Which rules were corrected?']
}

/** A question in plain words. The answer is put together from stored evidence; no AI model writes it. */
export default function Ask({ s, onRule }: { s: State; onRule?: (id: string) => void }) {
  const [q, setQ] = useState('')
  const [asked, setAsked] = useState('')
  const [only, setOnly] = useState(false)
  const [mode, setMode] = useState('hybrid')
  const [res, setRes] = useState<Result | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<unknown>(null)
  const ask = async (text: string) => {
    if (!text.trim() || busy) return
    setQ(text); setBusy(true); setErr(null)
    try { setRes(await call<Result>('POST', `/api/projects/${encodeURIComponent(s.project_id)}/knowledge/ask`, { source_revision: s.source_revision, query: text, mode, approved_only: only, document_types: [] })); setAsked(text) } catch (e) { setErr(e) } finally { setBusy(false) }
  }
  return (
    <div className="space-y-4">
      <form className="flex gap-2 max-w-3xl" onSubmit={(e) => { e.preventDefault(); ask(q) }}>
        <input type="search" aria-label="Ask about this program" placeholder="Ask about this program in your own words" className="h-11 flex-1 min-w-0 px-3 rounded-md border border-rule bg-surface text-base" value={q} onChange={(e) => setQ(e.target.value)} />
        <button className="h-11 px-5 rounded-md bg-accent text-surface font-semibold disabled:opacity-40" disabled={busy || !q.trim()}>{busy ? 'Looking…' : 'Ask'}</button>
      </form>
      <div className="flex flex-wrap gap-2" aria-label="Example questions">{questions(s).map((x) => <button key={x} disabled={busy} onClick={() => ask(x)} className="px-3 py-1.5 rounded-md border border-rule bg-surface text-sm hover:bg-elevated disabled:opacity-40">{x}</button>)}</div>
      <div className="flex flex-wrap gap-x-6 gap-y-2 text-sm items-start">
        <label className="!flex items-center gap-2"><input type="checkbox" checked={only} onChange={(e) => setOnly(e.target.checked)} />Only what an engineer approved</label>
        <details><summary className="text-muted">How it searches</summary><div className="pt-2 space-y-2 max-w-xl"><label>Method<select value={mode} onChange={(e) => setMode(e.target.value)}><option value="hybrid">Both together</option><option value="bm25">Same words (BM25)</option><option value="semantic">Same meaning (concept vectors)</option></select></label><p className="text-muted">BM25 ranks by shared words. The other method compares a fixed list of word groups, which is a rule of thumb and not a trained model. “Both together” merges the two rankings. The answer quotes stored evidence; no AI model writes it.</p></div></details>
      </div>
      <ErrorPanel error={err} />
      {res && <Panel title={asked}>
        <div className="p-4 space-y-4 text-sm">
          {res.answer && <p className="whitespace-pre-wrap text-[15px] leading-6">{res.answer}</p>}
          {res.warnings.map((w) => <p key={w} className="text-warn">{w}</p>)}
          {!res.results.length ? <Empty>No stored evidence fits this question.</Empty> : <div><h3 className="font-semibold mb-1">Where this comes from</h3><ol className="divide-y divide-line border-y border-line">{res.results.map((h) => { const at = h.source_refs[0]; return (
            <li key={h.chunk_id} className="py-2.5"><div className="flex flex-wrap items-center gap-2"><span className="font-mono text-[13px] font-semibold">{at.file_id}, line {at.start_line}{at.end_line > at.start_line && ` to ${at.end_line}`}</span><Chip tone="neutral">{words(h.document_type)}</Chip>{h.rule_id && <Chip tone={h.approval_status === 'approved' ? 'pass' : h.approval_status === 'rejected' ? 'fail' : 'warn'}>{h.rule_id}: {h.approval_status === 'approved' ? 'approved' : words(h.approval_status || 'pending').toLowerCase()}</Chip>}{h.rule_id && onRule && <button className="text-accent underline" onClick={() => onRule(h.rule_id!)}>Open the rule</button>}</div>
              <details className="mt-1"><summary className="text-muted">Show the passage</summary><pre className="font-mono mt-1">{h.content.slice(0, 1200)}</pre><p className="text-xs text-muted mt-1">Rank {h.rank}. BM25 {h.bm25.toFixed(2)}, similarity {h.cosine.toFixed(3)}.</p></details></li>) })}</ol></div>}
        </div>
      </Panel>}
      {res && <div><Button variant="secondary" onClick={() => { setRes(null); setQ('') }}>Clear</Button></div>}
    </div>
  )
}
