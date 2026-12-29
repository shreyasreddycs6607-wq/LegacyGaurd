import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { USE_FIXTURES, api } from '../api'
import { currentProject, mode, useAdvanced } from '../saved'
import { useStore } from '../store'
import { Button, Chip, ErrorPanel, Panel, SkeletonRows } from '../ui'
import { getSystem, listProjects } from './modernize/client'
import { Reviewer, savedName, useLoad } from './modernize/parts'
import { Engines } from './Modernize'

const PARTS = [['ai', 'AI and ML'], ['security', 'Security'], ['storage', 'Storage and resources'], ['workspace', 'User and workspace'], ['status', 'System status']] as const
export const size = (n: number) => (n < 1024 ? `${n} bytes` : n < 1024 ** 2 ? `${(n / 1024).toFixed(0)} KB` : n < 1024 ** 3 ? `${(n / 1024 ** 2).toFixed(1)} MB` : `${(n / 1024 ** 3).toFixed(1)} GB`)
const Rows = ({ of }: { of: [string, React.ReactNode][] }) => <dl className="divide-y divide-line text-sm">{of.map(([k, v]) => <div key={k} className="px-4 py-2.5 grid sm:grid-cols-[15rem_1fr] gap-x-4"><dt className="text-muted">{k}</dt><dd className="min-w-0 break-words">{v}</dd></div>)}</dl>

export default function Settings() {
  const { part = 'ai' } = useParams()
  return (
    <div className="px-4 lg:px-8 py-7 space-y-5 max-w-[1200px]">
      <header><h1 className="text-3xl leading-tight">Settings</h1><p className="text-muted mt-1 max-w-2xl">How this server is set up. Most of it is decided where the server is started, so this page shows it and says how to change it. Keys are never shown.</p></header>
      <nav aria-label="Settings" className="flex overflow-x-auto overflow-y-hidden [scrollbar-width:thin] border-b border-rule">{PARTS.map(([k, l]) => <Link key={k} to={`/settings/${k}`} aria-current={part === k ? 'page' : undefined} className={`px-3 py-2 text-sm whitespace-nowrap border-b-[3px] ${part === k ? 'border-accent text-accent font-semibold' : 'border-transparent text-muted hover:text-ink'}`}>{l}</Link>)}</nav>
      {part === 'security' ? <Security /> : part === 'storage' ? <Storage /> : part === 'workspace' ? <WorkspacePart /> : part === 'status' ? <SystemStatus /> : <Ai />}
    </div>
  )
}

function Ai() {
  const { health, ai, refreshHealth, job } = useStore()
  const sys = useLoad(getSystem, 0)
  const [err, setErr] = useState<unknown>(null)
  const toggle = () => api.setReplay(!health?.replay_mode).then(refreshHealth).catch(setErr)
  const rows = [
    ['Analysis', 'One-line purpose per paragraph, a plain-English rule per branch arm, the purpose of each file. Line numbers come from the parser; line claims by the model are checked.', health?.models?.analysis],
    ['Test inputs', 'Inputs as JSON field values aimed at target arms. Never expected outputs: GnuCOBOL produces those.', health?.models?.generation],
    ['Repair loop', 'Uncovered arms and failed attempts go back to the model, up to 4 rounds. Then up to 2 rounds ask for inputs that expose changes to the translation no test noticed.', health?.models?.generation],
    ['Conversion and suggested fixes', 'New code from the source and the approved rules, and corrected versions after a failed test. A person accepts or refuses each correction.', health?.models?.generation],
    ['Baseline (evaluation only)', 'One-shot: 10 tests with guessed outputs, scored field by field against GnuCOBOL.', health?.models?.generation],
  ]
  const local = [
    ['Detected business domain', sys.data?.domain_model ? 'A nearest-centroid model on word weights, trained on labelled programs (LG_DOMAIN_MODEL). Without a readable file it falls back to counting typical words.' : 'Counts words that are typical for a domain. A rule of thumb, not a trained model.'],
    ['Relevant business knowledge', 'BM25 ranks by shared words, concept vectors by a fixed list of word groups, and the two rankings are merged. No model was trained.'],
    ['Likely cause of failure', 'Fixed checks on the difference, the source lines and the rules. A model explains it only when you ask.'],
    ['Unusual behavior detected', 'Compares run times and output sizes with earlier runs. Statistics, not a trained model.'],
    ['Migration risk assessment', 'Points added up by fixed rules and capped at 100. It says where to look first, not what will fail.'],
  ]
  return (
    <div className="space-y-4">
      <Panel title={`Where ${ai} is used`}><table className="data"><thead><tr><th>Task</th><th>What it does</th><th>Model</th></tr></thead><tbody>{rows.map(([t, d, m]) => <tr key={t}><td className="font-medium">{t}</td><td>{d}</td><td className="font-mono">{m ?? '-'}</td></tr>)}</tbody></table>
        <p className="px-4 py-3 text-sm text-muted border-t border-line">{ai === 'Ollama' ? 'The model runs on this machine or its private network; no source code goes to a cloud service.' : 'The source of the program is sent to Google Gemini on a free tier. Use only code you may share.'} The model is chosen where the server is started.</p></Panel>
      <Panel title="What works without an AI model"><table className="data"><thead><tr><th>Result</th><th>How it is made</th></tr></thead><tbody>{local.map(([t, d]) => <tr key={t}><td className="font-medium whitespace-nowrap">{t}</td><td>{d}</td></tr>)}</tbody></table></Panel>
      <Panel title="Use today"><Rows of={[[ai === 'Ollama' ? 'Local model' : 'API key', !health ? '-' : ai === 'Ollama' ? health.backend_problem ? <Chip tone="fail">Not ready: {health.backend_problem}</Chip> : <Chip tone="pass">Ready</Chip> : health.gemini_key_loaded ? <Chip tone="pass">Loaded on the server</Chip> : <Chip tone="fail">Missing</Chip>], ['Model calls today', health?.gemini_calls_today ?? '-'], ['Test generation now', job ? `Round ${job.round} of ${job.max_rounds}, ${job.status}` : 'None'], ['Saved replies only (replay mode)', health?.replay_mode ? <Chip tone="warn">On</Chip> : 'Off']]} />
        {health?.debug && <div className="px-4 py-3 border-t border-line flex flex-wrap items-center gap-3"><Button variant={health.replay_mode ? 'primary' : 'secondary'} onClick={toggle}>{health.replay_mode ? 'Turn replay mode off' : 'Turn replay mode on'}</Button><span className="text-sm text-muted">When on, only saved replies are used and an amber badge shows at the top.</span></div>}<ErrorPanel error={err} /></Panel>
    </div>
  )
}

export function Security() {
  const { data, err, reload } = useLoad(getSystem, 0)
  if (!data) return err ? <ErrorPanel error={err} onRetry={reload} /> : <SkeletonRows />
  const s = data.security, l = data.limits
  return <Panel title="Security"><Rows of={[
    ['Programs run', <span key="r"><Chip tone={s.isolation.safe ? 'pass' : 'fail'}>{s.isolation.safe ? 'Shut in' : 'Not run here'}</Chip> {s.isolation.text}</span>],
    ['Code that people bring', s.own_code ? 'Allowed (LG_OWN_CODE=1).' : 'Refused. Only the bundled programs run. Whoever starts the server can allow it with LG_OWN_CODE=1.'],
    ['Editing a translation in the Test lab', s.code_edit ? 'Allowed (LG_ALLOW_CODE_EDIT=1).' : 'Off.'], ['Demo switches', s.debug ? <Chip key="d" tone="warn">On (LG_DEBUG=1)</Chip> : 'Off.'],
    ['Sign-in', s.sign_in ? 'On. A session lasts 12 hours. Passwords are stored as scrypt hashes. The four demo accounts share a password that is public with the source code, so use accounts of your own for real work.' : 'Off (LG_LOGIN=0). Everybody who can open this page can use it, and the name on a decision is as stated.'],
    ['Activity log', 'Every action is written down with who and when. Lines cannot be changed or removed through the app.'],
    ['Keys', 'They stay on the server, in its environment. No page, log or answer shows one, and programs that run here cannot see them.'],
    ['Size limits', `${l.source_characters.toLocaleString('en-GB')} characters for one source, ${size(l.upload_bytes)} for one upload, ${l.copybooks} copybooks.`]]} /></Panel>
}

export function Storage() {
  const { data, err, reload } = useLoad(getSystem, 0)
  if (!data) return err ? <ErrorPanel error={err} onRetry={reload} /> : <SkeletonRows />
  const s = data.storage
  return <Panel title="Storage and resources"><Rows of={[['Database', size(s.database_bytes)], ['Free space on the disk', size(s.disk_free_bytes)], ['Projects', s.projects], ['Stored versions of project files', `${s.artifacts} (sources, rules, code, tests, results, documents)`], ['Events in the history', `${s.events}. They are only ever added.`], ['Tests in the Test lab', s.tests],
    ['How long it lasts', 'As long as the disk of the server. On the free Render plan a restart or a new version clears it, so download what you want to keep.'], ['Pipelines at the same time', 'One. Another project has to wait until it stops.']]} /></Panel>
}

function WorkspacePart() {
  const [who, setWho] = useState(savedName), advanced = useAdvanced(), id = currentProject.use()
  return <Panel title="User and workspace"><Rows of={[
    ['Reviewer', <span key="n"><Reviewer bare who={who} setWho={setWho} /><span className="block text-muted mt-1">Written beside every decision you make.</span></span>],
    ['Detail', <span key="d" className="space-y-1 block">{(['simple', 'advanced'] as const).map((m) => <label key={m} className="flex gap-2"><input type="radio" name="mode" checked={advanced === (m === 'advanced')} onChange={() => mode.set(m)} /><span><b>{m === 'simple' ? 'Simple' : 'Advanced'}</b> {m === 'simple' ? 'shows what is needed for the next step. Failures and warnings are always shown.' : 'also shows every technical part of a stage at once.'}</span></label>)}</span>],
    ['Current project', id ? <Link key="p" className="text-accent underline font-mono" to={`/modernize/${id}`}>{id}</Link> : 'None chosen yet'],
    ['Accounts', 'More accounts are made on the sign-in page with the creation code. Whoever runs the server has it: LG_CREATION_CODE, or data/creation_code.txt beside the database.'],
    ['Roles', 'None. Everybody who signs in sees every project and the whole activity log, and can decide.']]} /></Panel>
}

function SystemStatus() {
  const { health, healthError, refreshHealth, ai } = useStore()
  const { data, err, reload } = useLoad(listProjects, 0)
  return (
    <div className="space-y-4">
      <ErrorPanel error={healthError} onRetry={refreshHealth} />
      <Panel title="System status"><Rows of={[['Server', healthError ? <Chip key="s" tone="fail">Not reachable</Chip> : health ? <Chip key="s" tone="pass">Online</Chip> : 'Checking…'], ['GnuCOBOL', <span key="g" className="font-mono">{health?.cobc_version.replace(/^cobc \(GnuCOBOL\) /, '') ?? '-'}</span>], [ai, !health ? '-' : health.backend_problem ?? (ai === 'Gemini' && !health.gemini_key_loaded ? 'API key missing' : 'Ready')], ['Knowledge service', !data ? '-' : data.knowledge.connected ? 'Connected' : data.knowledge.reason], ['Data shown', USE_FIXTURES ? 'Fixture data, not live' : 'Live from this server']]} /></Panel>
      <ErrorPanel error={err} onRetry={reload} />
      {data && <Panel title="Running programs"><div className="p-4"><Engines r={data.runtimes} /></div></Panel>}
      <Panel title="About"><div className="p-4 text-sm space-y-2"><p><a className="text-accent underline" href="https://github.com/aws-samples/aws-mainframe-modernization-carddemo" target="_blank" rel="noreferrer">AWS CardDemo sample (Apache-2.0)</a>. README.md in the repository root: setup, models, where AI is used, sample licence.</p><p className="text-muted">The Render deployment is a demo host, not a production service. GnuCOBOL is not an IBM mainframe, and the CICS, DB2, IMS and MQ programs run on a stand-in.</p></div></Panel>
    </div>
  )
}
