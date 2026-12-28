import { useState, type ReactNode } from 'react'
import { Link } from 'react-router'
import { call } from '../api'
import { Button, Chip, Empty, ErrorPanel, Panel, SkeletonRows } from '../ui'
import { FIELD, day, useAct, useLoad } from './modernize/parts'

type Me = { login: string; role: string; role_name: string; workspace: string; rights: string[] }
type Request = { at: string; project_id: string | null; task: string; provider: string; model: string; classification: string; decision: 'sent' | 'blocked'; masked: Record<string, number>; characters: number }
export type Rules = {
  mode: string; modes: Record<string, string>; destination: string; provider: string; accounts: boolean; me: Me | null; workspace_policy: string | null; requests: Request[]; note: string
  limits: { file_bytes: number; upload_bytes: number; unpacked_bytes: number; files: number }
}
type Found = { classification: string; reason: string; findings: { line: number; category: string; severity: string; confidence: string }[]; sent_as: string }
type Row = { project_id: string; name: string }
type Space = {
  me: Me; policy: 'server' | 'local'; retention_days: number | null; roles: Record<string, string>
  projects: (Row & { classification: string; decided_by: string | null; state: string; findings: number; touched_at: string })[]
  storage: { projects: number; logical_bytes: number; stored_bytes: number; artifact_bytes: number; index_bytes: number; saved_pct: number | null; by_kind: Record<string, number>; quota: { workspace_bytes: number; projects: number }; durable: { ok: boolean; text: string } }
  members: { user_id: string; login: string; role: string; active: boolean }[] | null
  cleanup: { projects: (Row & { why: string })[]; kept: (Row & { why: string })[] } | null
  history: { at: string; actor: string; action: string; resource: string; result: string }[] | null
}

const MODES: Record<string, string> = { public_demo: 'Public demo', enterprise_cloud: 'Approved cloud', private: 'Local model only' }
const KINDS: Record<string, string> = { public: 'Open source or made up', unknown: 'Private', confidential: 'Confidential', restricted: 'Restricted' }
const plain = (s: string) => { const t = s.replace(/_/g, ' ').toLowerCase(); return t.charAt(0).toUpperCase() + t.slice(1) }
export const size = (n: number) => (n < 1024 ? `${n} bytes` : n < 1024 * 1024 ? `${(n / 1024).toFixed(1)} KB` : `${(n / 1024 / 1024).toFixed(1)} MB`)
const total = (m: Record<string, number>) => Object.values(m).reduce((a, b) => a + b, 0)

/** What may leave this server, who may see a project, what is stored and how it is removed. */
export default function Privacy() {
  const rules = useLoad(() => call<Rules>('GET', '/api/privacy'), 0)
  const [version, setVersion] = useState(0)
  const changed = () => { rules.reload(); setVersion((n) => n + 1) }
  const r = rules.data
  if (!r) return <div className="p-8">{rules.err ? <ErrorPanel error={rules.err} onRetry={rules.reload} /> : <SkeletonRows />}</div>
  return (
    <div className="px-4 lg:px-10 py-8 space-y-5 max-w-[1500px]">
      <h1 className="text-[2.4rem] leading-tight">Privacy</h1>
      <Panel title="What the AI model may read"><div className="p-4 space-y-2 text-sm">
        <p><Chip tone={r.mode === 'private' ? 'pass' : 'accent'}>{MODES[r.mode]}</Chip> <span className="ml-2">{r.modes[r.mode]}</span></p>
        <p className="text-muted">Requests go to {r.provider}{r.destination === 'local' ? ', on this machine or its private network' : ''}. Secrets and personal data are replaced before anything is sent, and put back in the answer here. The model never decides an expected output: GnuCOBOL does.</p>
        <p className="text-muted">{r.note}</p>
      </div></Panel>
      <Check />
      {r.accounts ? r.me ? <Workspace key={version} me={r.me} onChange={changed} /> : <SignIn onDone={changed} />
        : <Panel title="Private workspaces"><p className="p-4 text-sm">Off on this server: everyone who can open it sees every project. The operator turns them on with <code className="font-mono">LG_ACCOUNTS=1</code>.</p></Panel>}
      <Panel title={r.me ? "Your workspace's requests to the model" : 'Requests to the model'}>{!r.requests.length ? <Empty>None that held private code or masked values.</Empty> : (
        <table className="data"><thead><tr><th>When</th><th>Task</th><th>Model</th><th>Project</th><th>Result</th><th>Masked</th></tr></thead><tbody>
          {r.requests.map((q, i) => <tr key={i}><td>{day(q.at)}</td><td>{plain(q.task)}</td><td>{q.provider}, {q.model}</td><td className="font-mono">{q.project_id ?? '-'}</td>
            <td><Chip tone={q.decision === 'sent' ? 'neutral' : 'warn'}>{q.decision === 'sent' ? 'Sent' : 'Kept here'}</Chip></td><td>{total(q.masked) ? Object.entries(q.masked).map(([k, n]) => `${n} ${plain(k).toLowerCase()}`).join(', ') : 'nothing'}</td></tr>)}
        </tbody></table>)}</Panel>
    </div>
  )
}

function Check() {
  const [text, setText] = useState("       01 WS-DB-PASSWORD PIC X(12) VALUE 'Winter2026!'.\n      * Questions to asha.rao@bank.example\n")
  const [got, setGot] = useState<Found | null>(null)
  const { busy, err, act } = useAct(() => {})
  return (
    <Panel title="Try the masking"><div className="p-4 grid lg:grid-cols-2 gap-4 text-sm">
      <label className="block space-y-1.5"><span className="font-medium">Your text</span><textarea rows={7} spellCheck={false} className="w-full border border-rule rounded-md p-3 font-mono text-[13px] leading-5" value={text} onChange={(e) => { setText(e.target.value); setGot(null) }} /></label>
      <div className="space-y-1.5"><p className="font-medium">What a model would get</p>
        <pre tabIndex={0} aria-label="What a model would get" className="border border-line bg-elevated rounded-md p-3 font-mono text-[13px] leading-5 min-h-[10.5rem] max-h-80 overflow-auto whitespace-pre-wrap">{got?.sent_as ?? ''}</pre></div>
      <div className="lg:col-span-2 flex flex-wrap items-center gap-3"><Button disabled={!!busy || !text.trim()} onClick={() => act('check', async () => setGot(await call<Found>('POST', '/api/privacy/check', { text })))}>Check the text</Button>
        <span role="status">{got ? got.reason : 'The text is not stored and goes to no model.'}</span></div>
      <ErrorPanel error={err} />
    </div></Panel>
  )
}

function Input({ label, value, set, type = 'text', auto }: { label: string; value: string; set: (v: string) => void; type?: string; auto?: string }) {
  return <label className="block text-sm"><span className="block mb-1">{label}</span><input className={`${FIELD} w-full`} type={type} autoComplete={auto} value={value} onChange={(e) => set(e.target.value)} /></label>
}

function SignIn({ onDone }: { onDone: () => void }) {
  const [fresh, setFresh] = useState(false)
  const [name, setName] = useState(''), [login, setLogin] = useState(''), [password, setPassword] = useState('')
  const { busy, err, act } = useAct(onDone)
  const ready = login.trim() && password && (!fresh || (name.trim() && password.length >= 12))
  return (
    <Panel title="Your private workspace"><form className="p-4 max-w-md space-y-4" onSubmit={(e) => { e.preventDefault(); if (ready) act('in', () => call('POST', fresh ? '/api/workspace' : '/api/session', { name, login, password })) }}>
      <p className="text-sm text-muted">Projects in a workspace are seen only by its members. Sign in to bring your own program.</p>
      {fresh && <Input label="Name of the workspace" value={name} set={setName} auto="organization" />}
      <Input label="Sign-in name" value={login} set={setLogin} auto="username" />
      <Input label={fresh ? 'Password, at least 12 characters' : 'Password'} value={password} set={setPassword} type="password" auto={fresh ? 'new-password' : 'current-password'} />
      <ErrorPanel error={err} />
      <div className="flex flex-wrap items-center gap-4"><Button disabled={!!busy || !ready}>{fresh ? 'Create the workspace' : 'Sign in'}</Button>
        <button type="button" className="text-accent underline text-sm" onClick={() => setFresh(!fresh)}>{fresh ? 'Sign in instead' : 'Create a workspace'}</button></div>
    </form></Panel>
  )
}

function Workspace({ me, onChange }: { me: Me; onChange: () => void }) {
  const { data, err, reload } = useLoad(() => call<Space>('GET', '/api/workspace'), 0)
  const { busy, err: actErr, act } = useAct(reload)
  const [made, setMade] = useState<{ projects: (Row & { missing: string[] })[]; refused: { file_name: string; reason: string }[]; not_used: string[] } | null>(null)
  const can = (r: string) => me.rights.includes(r)
  const upload = (files: FileList | null) => files?.length && act('upload', async () => { setMade(null); const f = new FormData(); for (const x of files) f.append('files', x); setMade(await call('POST', '/api/projects/upload', f)) })
  if (!data) return err ? <ErrorPanel error={err} onRetry={reload} /> : <SkeletonRows />
  const s = data.storage
  return (
    <>
      <Panel title={me.workspace} actions={<><span className="text-sm">{me.login}, {me.role_name.toLowerCase()}</span><Button variant="secondary" onClick={() => act('out', async () => { await call('DELETE', '/api/session'); onChange() })}>Sign out</Button></>}>
        <div className="p-4 space-y-3 text-sm"><ErrorPanel error={actErr} />
          {can('write') && <label className="block"><span className="block mb-1.5 font-medium">Add your programs: COBOL files with their copybooks, or a ZIP archive</span>
            <input type="file" multiple accept=".cbl,.cob,.cobol,.cpy,.copy,.cpb,.zip" disabled={!!busy} onChange={(e) => { upload(e.target.files); e.target.value = '' }} /></label>}
          {busy === 'upload' && <p role="status">Checking the files…</p>}
          {made && <div role="status">{made.projects.map((p) => <p key={p.project_id}><Link className="text-accent underline font-medium" to={`/modernize/${p.project_id}`}>{p.name}</Link> is ready to read.{p.missing.length > 0 && ` Missing: ${p.missing.join(', ')}.`}</p>)}
            {made.refused.map((x) => <p key={x.file_name} className="text-warn">{x.file_name}: {x.reason}</p>)}{made.not_used.length > 0 && <p className="text-muted">Not used: {made.not_used.join(', ')}</p>}</div>}
        </div>
        {!data.projects.length ? <Empty>No projects yet.</Empty> : <table className="data"><thead><tr><th>Project</th><th>How sensitive</th><th>Last used</th><th /></tr></thead><tbody>
          {data.projects.map((p) => <ProjectRow key={p.project_id} p={p} canDecide={can('classify')} canDelete={can('manage')} busy={!!busy} act={act} />)}</tbody></table>}
      </Panel>
      <Panel title="Storage"><div className="p-4 space-y-3 text-sm">
        <p>{size(s.stored_bytes)} of {size(s.quota.workspace_bytes)} used, {s.projects} of {s.quota.projects} projects.{s.saved_pct != null && s.saved_pct > 0 && ` All versions of source, code, tests and results take ${size(s.artifact_bytes)} instead of ${size(s.logical_bytes)}, because a text that repeats is kept once and compressed. The search index takes ${size(s.index_bytes)}.`}</p>
        <div className="h-2 bg-elevated rounded-full overflow-hidden" aria-hidden><div className="h-full bg-accent" style={{ width: `${Math.min(100, (100 * s.stored_bytes) / s.quota.workspace_bytes)}%` }} /></div>
        {!s.durable.ok && <p className="text-warn">{s.durable.text}</p>}
        {can('manage') && <Keep d={data} busy={!!busy} act={act} />}
      </div></Panel>
      {data.members && <Members d={data} busy={!!busy} act={act} />}
      {data.history && <Panel title="History"><div className="max-h-96 overflow-auto"><table className="data"><thead><tr><th>When</th><th>Who</th><th>What</th><th>On</th><th>Result</th></tr></thead><tbody>
        {data.history.map((h, i) => <tr key={i}><td>{day(h.at)}</td><td>{h.actor}</td><td>{plain(h.action)}</td><td className="font-mono">{h.resource || '-'}</td><td>{h.result}</td></tr>)}</tbody></table></div></Panel>}
    </>
  )
}

type Act = ReturnType<typeof useAct>['act']

function ProjectRow({ p, canDecide, canDelete, busy, act }: { p: Space['projects'][number]; canDecide: boolean; canDelete: boolean; busy: boolean; act: Act }) {
  const [ask, setAsk] = useState<'' | 'public' | 'delete'>(''), [typed, setTyped] = useState('')
  const set = (classification: string, confirm = false) => act('class', async () => { await call('POST', `/api/projects/${p.project_id}/privacy`, { classification, confirm }); setAsk('') })
  if (p.state !== 'active') return <tr><td>{p.name}</td><td colSpan={3} className="text-muted">Is being deleted</td></tr>
  return (
    <>
      <tr><td><Link className="text-accent underline font-semibold" to={`/modernize/${p.project_id}`}>{p.name}</Link></td>
        <td>{canDecide ? <select aria-label={`How sensitive ${p.name} is`} className={FIELD} disabled={busy} value={p.classification} onChange={(e) => (e.target.value === 'public' ? setAsk('public') : set(e.target.value))}>{Object.entries(KINDS).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select> : KINDS[p.classification]}
          {p.findings > 0 && <span className="text-warn ml-3">{p.findings} {p.findings === 1 ? 'secret or personal value' : 'secrets or personal values'} found</span>}</td>
        <td>{day(p.touched_at)}</td><td>{canDelete && <button className="text-fail underline" onClick={() => setAsk('delete')}>Delete</button>}</td></tr>
      {ask && <tr><td colSpan={4}><div className="py-2 flex flex-wrap items-center gap-3 text-sm">{ask === 'public'
        ? <><span>Is this code open source or made up, with nobody's secrets or data in it? The AI model will read it.</span><Button disabled={busy} onClick={() => set('public', true)}>Yes, it is public</Button></>
        : <><label>Its source, code, tests and results are removed for good. Type {p.name} to delete it. <input className={`${FIELD} ml-2`} value={typed} onChange={(e) => setTyped(e.target.value)} /></label><Button variant="danger" disabled={busy || typed !== p.name} onClick={() => act('delete', () => call('DELETE', `/api/projects/${p.project_id}?confirm=${encodeURIComponent(typed)}`))}>Delete the project</Button></>}
        <Button variant="secondary" onClick={() => setAsk('')}>Cancel</Button></div></td></tr>}
    </>
  )
}

function Keep({ d, busy, act }: { d: Space; busy: boolean; act: Act }) {
  const set = (body: object) => act('policy', () => call('PATCH', '/api/workspace', body))
  const c = d.cleanup, names = (rows: Row[]): ReactNode => rows.map((p) => p.name).join(', ')
  return (
    <div className="space-y-3 pt-1">
      <div className="flex flex-wrap gap-6">
        <label>Delete projects nobody used for <select className={`${FIELD} ml-1`} disabled={busy} value={d.retention_days ?? ''} onChange={(e) => set({ retention_days: e.target.value ? Number(e.target.value) : null })}><option value="">never</option>{[...new Set([30, 90, 365, ...(d.retention_days ? [d.retention_days] : [])])].sort((a, b) => a - b).map((n) => <option key={n} value={n}>{n} days</option>)}</select></label>
        <label>AI model <select className={`${FIELD} ml-1`} disabled={busy} value={d.policy} onChange={(e) => set({ policy: e.target.value })}><option value="server">as the server allows</option><option value="local">a local model only</option></select></label>
      </div>
      {!!c?.projects.length && <div className="flex flex-wrap items-center gap-3"><span>Due for deletion within the hour: {names(c.projects)}.</span><Button variant="danger" disabled={busy} onClick={() => act('clean', () => call('POST', '/api/workspace/cleanup'))}>Delete them now</Button></div>}
      {!!c?.kept.length && <p className="text-muted">Kept, because an engineer decided on them: {names(c.kept)}.</p>}
    </div>
  )
}

function Members({ d, busy, act }: { d: Space; busy: boolean; act: Act }) {
  const [login, setLogin] = useState(''), [password, setPassword] = useState(''), [role, setRole] = useState('engineer')
  const change = (uid: string, body: object) => act('member', () => call('PATCH', `/api/workspace/members/${uid}`, body))
  const roles = Object.entries(d.roles).map(([k, t]) => <option key={k} value={k}>{t}</option>)
  return (
    <Panel title="Members"><table className="data"><thead><tr><th>Sign-in name</th><th>Role</th><th /></tr></thead><tbody>
      {d.members!.map((m) => <tr key={m.user_id}><td className={m.active ? '' : 'text-muted line-through'}>{m.login}</td><td><select aria-label={`Role of ${m.login}`} className={FIELD} disabled={busy || !m.active} value={m.role} onChange={(e) => change(m.user_id, { role: e.target.value })}>{roles}</select></td>
        <td><button className={m.active ? 'text-fail underline' : 'text-accent underline'} disabled={busy} onClick={() => change(m.user_id, { active: !m.active })}>{m.active ? 'Remove' : 'Let in again'}</button></td></tr>)}</tbody></table>
      <form className="p-4 flex flex-wrap items-end gap-3" onSubmit={(e) => { e.preventDefault(); act('add', async () => { await call('POST', '/api/workspace/members', { login, password, role }); setLogin(''); setPassword('') }) }}>
        <Input label="Sign-in name" value={login} set={setLogin} auto="off" /><Input label="First password, 12 characters" value={password} set={setPassword} type="password" auto="new-password" />
        <label className="block text-sm"><span className="block mb-1">Role</span><select className={FIELD} value={role} onChange={(e) => setRole(e.target.value)}>{roles}</select></label>
        <Button disabled={busy || !login.trim() || password.length < 12}>Add the member</Button></form>
    </Panel>
  )
}
