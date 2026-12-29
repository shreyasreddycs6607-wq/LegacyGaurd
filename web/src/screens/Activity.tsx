import { useState } from 'react'
import { Link } from 'react-router'
import { API_BASE, USE_FIXTURES, call } from '../api'
import { Button, Chip, Empty, ErrorPanel, Panel, SkeletonRows, buttonClass } from '../ui'
import { FIELD, useLoad } from './modernize/parts'

export type Line = { seq: number; at: string; who: string; action: string; place: string; details: string; outcome: string }
type Page = { rows: Line[]; more: boolean; people: string[]; actions: string[]; total: number }
type Filter = { who: string; action: string; text: string; from: string; to: string }

/** The filter as the server wants it. Days are the reader's own days, so they become moments in UTC. */
export function query(f: Filter) {
  const q = new URLSearchParams()
  for (const k of ['who', 'action', 'text'] as const) if (f[k].trim()) q.set(k, f[k].trim())
  if (f.from) q.set('since', new Date(`${f.from}T00:00:00`).toISOString())
  if (f.to) { const d = new Date(`${f.to}T00:00:00`); d.setDate(d.getDate() + 1); q.set('until', d.toISOString()) }
  return q
}
/** Lines grouped by the reader's day, newest first. */
export function days(rows: Line[]) {
  const out: { day: string; rows: Line[] }[] = []
  for (const r of rows) {
    const day = new Date(r.at).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })
    if (out.at(-1)?.day !== day) out.push({ day, rows: [] })
    out.at(-1)!.rows.push(r)
  }
  return out
}
const project = (place: string) => place.match(/\((P-[\w-]+)\)$/)?.[1]

const NONE: Filter = { who: '', action: '', text: '', from: '', to: '' }
/** Who did what, and when. Everybody who is signed in sees all of it. */
export default function Activity() {
  const [f, setF] = useState(NONE), [old, setOld] = useState<Line[]>([]), [more, setMore] = useState<boolean | null>(null), [err, setErr] = useState<unknown>(null)
  const q = query(f), key = q.toString()
  const { data, err: loadErr, reload } = useLoad(() => call<Page>('GET', `/api/activity?${key}`), key)
  if (USE_FIXTURES) return <p className="p-8">The activity log needs the live API.</p>
  const set = (x: Partial<Filter>) => { setF({ ...f, ...x }); setOld([]); setMore(null) }
  const rows = [...(data?.rows ?? []), ...old]
  const older = () => call<Page>('GET', `/api/activity?${key}&before=${rows.at(-1)!.seq}`).then((p) => { setOld([...old, ...p.rows]); setMore(p.more); setErr(null) }).catch(setErr)
  const file = new URLSearchParams(q); file.set('minutes', String(-new Date().getTimezoneOffset()))
  return (
    <div className="px-4 lg:px-8 py-7 space-y-5 max-w-[1400px]">
      <header className="flex flex-wrap items-end gap-4"><div className="flex-1 min-w-72"><h1 className="text-3xl leading-tight">Activity</h1><p className="text-muted mt-1 max-w-2xl">Every action on this server, with who did it and when. Everybody who is signed in sees it. Lines are only added, never changed or removed.</p></div>
        <Button variant="secondary" onClick={() => { setOld([]); setMore(null); reload() }}>Refresh</Button><a className={buttonClass()} href={`${API_BASE}/api/activity/export?${file}`} download>Download Excel file</a></header>
      <div className="flex flex-wrap gap-x-4 gap-y-3 items-end text-sm">
        <label><span className="block text-muted mb-1">Who</span><select className={FIELD} value={f.who} onChange={(e) => set({ who: e.target.value })}><option value="">Everyone</option>{data?.people.map((x) => <option key={x}>{x}</option>)}</select></label>
        <label><span className="block text-muted mb-1">What</span><select className={`${FIELD} max-w-64`} value={f.action} onChange={(e) => set({ action: e.target.value })}><option value="">Everything</option>{data?.actions.map((x) => <option key={x}>{x}</option>)}</select></label>
        <label><span className="block text-muted mb-1">From</span><input type="date" className={FIELD} value={f.from} onChange={(e) => set({ from: e.target.value })} /></label>
        <label><span className="block text-muted mb-1">To</span><input type="date" className={FIELD} value={f.to} onChange={(e) => set({ to: e.target.value })} /></label>
        <label><span className="block text-muted mb-1">Find</span><input type="search" className={`${FIELD} w-56`} placeholder="Project, rule or word" value={f.text} onChange={(e) => set({ text: e.target.value })} /></label>
        {key && <button className="text-accent underline h-9" onClick={() => set(NONE)}>Clear</button>}
        {data && <span className="text-muted h-9 flex items-center">{data.total} lines in the log</span>}
      </div>
      <ErrorPanel error={err ?? loadErr} onRetry={reload} />
      {!data ? loadErr == null && <SkeletonRows /> : !rows.length ? <Panel><Empty>{key ? 'No line fits.' : 'Nothing happened yet.'}</Empty></Panel> : days(rows).map((d) => (
        <Panel key={d.day} title={d.day}><table className="data"><thead><tr><th className="w-24">Time</th><th className="w-36">Who</th><th className="w-72">What</th><th className="w-64">Where</th><th>Details</th><th className="w-28">Result</th></tr></thead><tbody>{d.rows.map((r) => { const p = project(r.place), ok = r.outcome === 'Done'; return (
          <tr key={r.seq}><td className="tnum whitespace-nowrap">{new Date(r.at).toLocaleTimeString('en-GB')}</td><td className="font-semibold">{r.who}</td><td>{r.action}</td><td>{p ? <Link className="text-accent underline" to={`/modernize/${p}/history`}>{r.place}</Link> : r.place || '-'}</td><td className="break-words max-w-xl">{r.details || '-'}{!ok && <span className="block text-fail">{r.outcome.replace(/^Not done: /, '')}</span>}</td><td><Chip tone={ok ? 'pass' : 'fail'}>{ok ? 'Done' : 'Not done'}</Chip></td></tr>) })}</tbody></table></Panel>))}
      {(more ?? data?.more) && <Button variant="secondary" onClick={older}>Show older lines</Button>}
      <p className="text-sm text-muted">The Excel file holds the lines that fit the filter, and a second sheet with the full history of every project. Opening a screen is not logged.</p>
    </div>
  )
}
