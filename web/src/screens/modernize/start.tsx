// Starting a project and finding one again: used by the Dashboard, Projects and Modernize.
import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { readFiles } from '../../recognised'
import { currentProject } from '../../saved'
import { Button, Chip, Empty, ErrorPanel, Panel, buttonClass } from '../../ui'
import { createProject, listSamples, type ProjectList, type ProjectRow } from './client'
import { FIELD, day, savedName, share, useAct, useLoad } from './parts'
import { rowStates, verdict } from './stages'
import Track from './Track'

/** Makes a project and opens it. Nothing runs and no AI model is asked until the person presses Start Modernization. */
export function useStart() {
  const go = useNavigate()
  const { busy, err, act } = useAct(() => {})
  const make = (name: string, body: object) => act(name, async () => { const p = await createProject({ ...body, actor: savedName() }); currentProject.set(p.project_id); go(`/modernize/${p.project_id}`) })
  const upload = (files: File[]) => { if (files.length) act('upload', async () => { const f = await readFiles(files, null); const p = await createProject({ source: f.source, file_name: f.name, copybooks: f.copybooks, actor: savedName() }); currentProject.set(p.project_id); go(`/modernize/${p.project_id}`) }) }
  return { busy, err, make, upload }
}
type Start = ReturnType<typeof useStart>

export function UploadButton({ s, own, label = 'Upload files', primary }: { s: Start; own: boolean | undefined; label?: string; primary?: boolean }) {
  const off = !!s.busy || !own
  return <label className={`${buttonClass(primary ? 'primary' : 'secondary')} focus-within:outline-2 focus-within:outline-accent focus-within:outline-offset-2 ${off ? 'opacity-40' : 'cursor-pointer'}`}>{s.busy === 'upload' ? 'Reading the files…' : label}<input type="file" multiple className="sr-only" disabled={off} onChange={(e) => { s.upload(Array.from(e.target.files ?? [])); e.target.value = '' }} /></label>
}

export function StartProject({ data }: { data: ProjectList | null }) {
  const s = useStart()
  const samples = useLoad(listSamples, 0)
  const [sample, setSample] = useState('banking/LOANELIG')
  const [module, setModule] = useState('CBACT04C')
  const box = 'space-y-2 p-4 border-b md:odd:border-r xl:border-b-0 xl:border-r xl:last:border-r-0 border-line'
  return (
    <>
      <ErrorPanel error={s.err} />
      <Panel title="Start a project"><div className="grid md:grid-cols-2 xl:grid-cols-4 text-sm">
        <div className={box}><h3 className="font-semibold">A short example</h3><p className="text-muted">A bank withdrawal in 40 lines. It shows every stage, and has a version with a planted mistake.</p><Button disabled={!!s.busy} onClick={() => s.make('example', { example: 'withdraw' })}>Use the withdrawal example</Button></div>
        <div className={box}><h3 className="font-semibold">A sample company</h3><p className="text-muted">Banking, payroll or insurance, with limits in copybooks. The companies are made up.</p>{samples.err ? <ErrorPanel error={samples.err} onRetry={samples.reload} /> : <div className="flex gap-2"><select aria-label="Sample program" className={`${FIELD} min-w-0`} value={sample} onChange={(e) => setSample(e.target.value)}>{(samples.data ?? []).map((d) => <optgroup key={d.domain} label={d.title}>{d.programs.map((m) => <option key={m} value={`${d.domain}/${m}`}>{m}</option>)}</optgroup>)}</select><Button variant="secondary" disabled={!!s.busy || !samples.data} onClick={() => s.make('sample', { sample })}>Use it</Button></div>}</div>
        <div className={box}><h3 className="font-semibold">A CardDemo batch program</h3><p className="text-muted">Real batch programs with record files. The online programs are on <Link className="text-accent underline" to="/programs">Programs</Link>.</p><div className="flex gap-2"><select aria-label="CardDemo program" className={`${FIELD} min-w-0`} value={module} onChange={(e) => setModule(e.target.value)}>{(data?.programs ?? [module]).map((m) => <option key={m}>{m}</option>)}</select><Button variant="secondary" disabled={!!s.busy} onClick={() => s.make('module', { module })}>Use it</Button></div></div>
        <div className={box}><h3 className="font-semibold">Your own program</h3><p className="text-muted">{data && !data.own_code ? <>Off on this server. Run LegacyGuard yourself with LG_OWN_CODE=1. <Link className="text-accent underline" to="/programs">Programs</Link> still says which CardDemo program a file is.</> : 'One COBOL file with its copybooks. The AI model reads it, so use only code you may share.'}</p><UploadButton s={s} own={data?.own_code} /></div>
      </div></Panel>
    </>
  )
}

const PAGE = 10
export function ProjectTable({ projects, chosen, onChoose }: { projects: ProjectRow[]; chosen?: string; onChoose?: (id: string) => void }) {
  const [text, setText] = useState('')
  const [page, setPage] = useState(0)
  const fits = projects.filter((p) => `${p.name} ${p.project_id}`.toLowerCase().includes(text.trim().toLowerCase()))
  const last = Math.max(0, Math.ceil(fits.length / PAGE) - 1), at = Math.min(page, last)
  if (!projects.length) return <Empty>No projects yet. Start one above, for example with the withdrawal example.</Empty>
  return (
    <>
      {projects.length > PAGE && <div className="px-4 py-2 border-b border-line flex items-center gap-3 text-sm"><input type="search" aria-label="Find a project" placeholder="Find a project" className={`${FIELD} w-56`} value={text} onChange={(e) => { setText(e.target.value); setPage(0) }} /><span className="text-muted flex-1">{fits.length} of {projects.length}</span></div>}
      {!fits.length ? <Empty>No project has that name.</Empty> : <table className="data"><thead><tr><th>Project</th><th>Status</th><th>Progress</th><th>Tests that match</th><th>Last change</th><th /></tr></thead><tbody>
        {fits.slice(at * PAGE, (at + 1) * PAGE).map((p) => { const v = verdict(p); return (
          <tr key={p.project_id} className={p.project_id === chosen ? 'bg-tint' : ''}>
            <td>{onChoose ? <button className="text-accent underline font-semibold text-left" aria-pressed={p.project_id === chosen} onClick={() => onChoose(p.project_id)}>{p.name}</button> : <Link className="text-accent underline font-semibold" to={`/modernize/${p.project_id}`}>{p.name}</Link>}<span className="block font-mono text-xs text-muted">{p.project_id}</span></td>
            <td><Chip tone={v.tone}>{v.text}</Chip></td><td><Track states={rowStates(p)} /></td>
            <td>{p.metrics ? share(p.metrics.passed, p.metrics.comparable, p.metrics.parity_pct) : 'Not compared'}</td><td className="whitespace-nowrap">{day(p.updated_at ?? p.created_at)}</td>
            <td><Link className="text-accent underline whitespace-nowrap" to={`/modernize/${p.project_id}`} aria-label={`Open ${p.name}`}>Open</Link></td>
          </tr>) })}
      </tbody></table>}
      {last > 0 && <div className="px-4 py-2 border-t border-line flex items-center gap-3 text-sm"><Button variant="secondary" disabled={!at} onClick={() => setPage(at - 1)}>Earlier page</Button><span className="text-muted">Page {at + 1} of {last + 1}</span><Button variant="secondary" disabled={at === last} onClick={() => setPage(at + 1)}>Next page</Button></div>}
    </>
  )
}
