import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router'
import { api } from '../api'
import { useStore } from '../store'
import { Button, Chip, Empty, ErrorPanel, Meter, Panel } from '../ui'
import type { Focus } from '../CodeView'
import ProgramMap from '../ProgramMap'
import Split from './Split'

const STOP: Record<string, string> = {
  plateau: 'Coverage plateau: a round added no new coverage',
  round_limit: 'Round limit reached (4 rounds)',
  all_arms_covered: 'Every branch arm is covered',
  only_dead_code_left: 'Every branch arm that can run is covered; the rest is dead code',
  quota: 'The AI model is unavailable, or its quota is used up',
  replay_miss: 'Replay mode had no saved reply for the next round',
  error: 'The loop failed (see the log)',
}

function lineTone(l: string) {
  if (/: hit \(/.test(l) || /Round \d+ done/.test(l)) return 'text-pass'
  if (/: missed \(/.test(l) || /failed|unavailable/i.test(l)) return 'text-fail'
  if (/Invalid record|retry \d|429|saved replies/.test(l)) return 'text-warn'
  return 'text-ink'
}

export default function Generate() {
  const s = useStore()
  const nav = useNavigate()
  const [err, setErr] = useState<unknown>(null)
  const [starting, setStarting] = useState(false)
  const [focus, setFocus] = useState<Focus>(null)
  const job = s.job
  const running = job?.status === 'running' || job?.status === 'queued'
  const feed = useRef<HTMLDivElement>(null)
  useEffect(() => { feed.current?.scrollTo({ top: feed.current.scrollHeight }) }, [job?.log.length])

  const start = async () => {
    setErr(null); setStarting(true)
    try { s.startJob((await api.generate()).job_id) } catch (e) { setErr(e) } finally { setStarting(false) }
  }
  const lastRetry = running ? [...(job?.log ?? [])].reverse().find((l) => /retry \d+\/\d+/.test(l)) : undefined
  const model = job?.model ?? s.health?.models?.generation ?? s.ai

  return (
    <Split focus={focus} hit={job?.lines_hit} executable={job?.executable}>
      <div className="flex items-center gap-3">
        <Button onClick={start} disabled={running || starting}>{running ? 'Running…' : `Generate tests with ${model}`}</Button>
        <span className="text-sm text-muted">{s.ai} proposes inputs; GnuCOBOL runs every test and decides the outputs.</span>
      </div>
      <ErrorPanel error={err} onRetry={start} />
      <ErrorPanel error={s.jobError} />

      {!job && !running ? (
        <Panel><Empty>No generation job run yet. Click Generate tests to propose inputs and measure GnuCOBOL coverage.</Empty></Panel>
      ) : (
        <>
          <Panel title="Coverage" actions={
            <div className="flex items-center gap-2 text-sm">
              <span className="text-muted">Round</span>
              {Array.from({ length: job?.max_rounds ?? 4 }, (_, i) => (
                <span key={i} className={`w-6 h-6 flex items-center justify-center border font-mono text-xs ${i + 1 < (job?.round ?? 0) || (i + 1 === job?.round && job?.status === 'done') ? 'bg-accent text-page border-accent' : i + 1 === job?.round ? 'border-accent text-accent font-semibold' : 'border-line text-muted'}`}>{i + 1}</span>
              ))}
              {job && <Chip tone={job.status === 'done' ? 'pass' : job.status === 'failed' ? 'fail' : 'accent'}>{job.status}</Chip>}
            </div>}>
            <div className="p-3 grid grid-cols-2 gap-6">
              <Meter label="Line coverage" pct={job?.line_pct ?? 0} />
              <Meter label="Branch arm coverage" pct={job?.arm_pct ?? 0} />
            </div>
            {job?.mutation && job.mutation.mutants > 0 && (
              <div className="px-3 pb-3 text-sm"><b className="font-mono">{job.mutation.caught} of {job.mutation.mutants}</b> single changes to the Python translation are noticed by these tests. <span className="text-muted">Branch coverage shows a line ran; this shows its values are checked.</span></div>
            )}
            {lastRetry && <div className="mx-3 mb-3 border border-warn-border bg-warn-bg px-3 py-2 text-sm"><b className="text-warn">The model returned HTTP 429.</b> <span className="font-mono">{lastRetry.slice(9)}</span></div>}
            {job?.log.some((l) => l.includes('using saved replies')) && <div className="mx-3 mb-3 border border-warn-border bg-warn-bg px-3 py-2 text-sm font-semibold text-warn">Gemini quota reached - using saved replies</div>}
            {job?.stop_reason && (
              <div className={`mx-3 mb-3 border px-3 py-2 text-sm ${job.stop_reason === 'quota' || job.stop_reason === 'error' || job.stop_reason === 'replay_miss' ? 'border-fail-border bg-fail-bg' : 'border-line bg-page'}`}>
                <b>Stopped:</b> {STOP[job.stop_reason] ?? job.stop_reason}
                {job.error && <div className="font-mono text-[13px] mt-1">{job.error}</div>}
                {job.stop_reason === 'quota' && <div className="mt-1">Tests from earlier rounds are kept. Try again later to continue.</div>}
              </div>
            )}
          </Panel>

          {s.source && job?.executable && job.executable.length > 0 && (
            <Panel title="What the tests reached"><ProgramMap source={s.source} hit={job.lines_hit} executable={job.executable} onPick={(n) => setFocus({ start: n, end: n, nonce: Math.random() })} /></Panel>
          )}

          {job?.rounds && job.rounds.length > 0 && (
            <Panel title="Rounds">
              <table className="data"><thead><tr><th>Round</th><th>Targets</th><th>Tests</th><th>Hit target</th><th>Invalid records</th><th>Lines</th><th>Arms</th></tr></thead>
                <tbody>{job.rounds.map((r, i) => (
                  <tr key={i}><td className="font-mono">{r.round === 0 ? <span title="Written by LegacyGuard, not by a model: missing files, boundary values and failing file operations">built in</span> : r.round > job.max_rounds ? <span title="Asked for inputs that expose changes to the translation no test noticed">changes {r.round - job.max_rounds}</span> : r.round}</td><td className="font-mono">{r.targets.join(' ')}</td><td className="font-mono">{r.tests}</td>
                    <td className="font-mono">{r.verified}/{r.tests}</td><td className={`font-mono ${r.encode_errors ? 'text-warn' : ''}`}>{r.encode_errors}</td>
                    <td className="font-mono">{r.line_pct}%</td><td className="font-mono">{r.arm_pct == null ? '-' : `${r.arm_pct}%`}</td></tr>
                ))}</tbody></table>
            </Panel>
          )}

          <Panel title="Log">
            <div ref={feed} className="font-mono text-[13px] h-80 overflow-auto bg-page">
              {(job?.log ?? []).map((l, i) => (
                <div key={i} className="flex hover:bg-surface"><span className="w-10 shrink-0 text-right pr-3 text-muted select-none">{i + 1}</span><span className={`whitespace-pre-wrap ${lineTone(l)}`}>{l}</span></div>
              ))}
              {running && <div className="pl-10 text-muted">waiting for the next result…</div>}
              {!running && job && !job.log.length && <div className="p-3 text-muted">This job ran before the server last restarted, so its log was not kept. Run generation again to see a live log.</div>}
            </div>
          </Panel>
          {job?.status === 'done' && <Button onClick={() => nav('/review')}>Next: Review</Button>}
        </>
      )}
    </Split>
  )
}
