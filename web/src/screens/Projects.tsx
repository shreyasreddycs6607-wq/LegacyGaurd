import { Link, useNavigate } from 'react-router'
import { projectState } from '../knowledge/state'
import { currentProject } from '../saved'
import { Button, Chip, ErrorPanel, Panel, SkeletonRows } from '../ui'
import { get, listProjects, type Pipeline, type Project } from './modernize/client'
import { day, useLoad } from './modernize/parts'
import { HELP, STAGES, halted, hasMoved, projectVerdict, stageStates } from './modernize/stages'
import { ProjectTable, StartProject } from './modernize/start'
import Track from './modernize/Track'

/** What to do next with a project, as one button: the first stage that is not done, or what the pipeline waits for. */
export function nextAction(p: Project, run: Pipeline | null): { label: string; tab: string } {
  const h = HELP[run?.current_stage ?? '']
  if (hasMoved(run)) return { label: 'Continue the pipeline', tab: '' }
  if (h && halted(run)) return h
  if (p.analysis.unsupported.length || p.analysis.unresolved.length) return { label: 'See what is missing', tab: 'source' }
  if (run?.status === 'running') return { label: 'Watch the progress', tab: '' }
  if (!run?.pipeline_run_id && !p.conversion && !p.suite) return { label: 'Go to Start Modernization', tab: '' }
  const states = stageStates(p, run), next = STAGES.find((s) => states[s.id] !== 'done')
  return next ? { label: `Go on with ${next.title.toLowerCase()}`, tab: next.parts[0].tab } : { label: 'Open the report', tab: 'documents' }
}

/** Every project, and the facts about the chosen one. The choice stays for the other screens. */
export default function Projects() {
  const { data, err, reload } = useLoad(listProjects, 0)
  const saved = currentProject.use()
  const id = data?.projects.some((p) => p.project_id === saved) ? saved : ''
  return (
    <div className="px-4 lg:px-8 py-7 space-y-5 max-w-[1500px]">
      <header><h1 className="text-3xl leading-tight">Projects</h1><p className="text-muted mt-1 max-w-3xl">A project holds one program with its copybooks, rules, code versions, tests and decisions. To look at all 44 CardDemo programs, open <Link className="text-accent underline" to="/programs">Programs</Link>.</p></header>
      <div className={`grid gap-5 items-start ${id ? '2xl:grid-cols-[1fr_27rem]' : ''}`}>
        <Panel title="All projects">{err ? <div className="p-4"><ErrorPanel error={err} onRetry={reload} /></div> : !data ? <SkeletonRows rows={4} /> : <ProjectTable projects={data.projects} chosen={id} onChoose={currentProject.set} />}</Panel>
        {id && <Chosen key={id} id={id} />}
      </div>
      <StartProject data={data} />
    </div>
  )
}

function Chosen({ id }: { id: string }) {
  const go = useNavigate()
  const { data, err, reload } = useLoad(() => Promise.all([get<Project>(id), get<Pipeline>(id, '/pipeline/status')]), 0)
  const know = useLoad(async () => (data ? projectState(id, data[0].files[0].content) : null), !!data)
  if (!data) return <Panel title="Chosen project">{err ? <div className="p-4"><ErrorPanel error={err} onRetry={reload} /></div> : <SkeletonRows rows={5} cols={2} />}</Panel>
  const [p, run] = data, a = p.analysis, v = projectVerdict(p, run), next = nextAction(p, run), states = stageStates(p, run)
  const books = p.files.slice(1), copies = a.dependencies.filter((d) => d.kind === 'copybook')
  const facts: [string, React.ReactNode][] = [
    ['Status', <Chip key="s" tone={v.tone}>{v.text}</Chip>], ['Program', `${a.program_id}, ${a.lines} lines`],
    ['Detected business domain', know.data ? know.data.state ? `${know.data.state.domain.label}${know.data.old ? ' (from an earlier source)' : ''}` : 'Known after the first run' : know.err ? 'Not available' : 'Looking…'],
    ['Dependencies', a.unresolved.length ? <span key="d" className="text-warn font-medium">Missing: {a.unresolved.join(', ')}</span> : copies.length ? `${copies.length} ${copies.length === 1 ? 'copybook' : 'copybooks'}, all found` : 'It needs no other files'],
    ['Files', `${p.files[0].file_name}${books.length ? ` and ${books.length} more: ${books.map((f) => f.file_name).join(', ')}` : ''}`], ['Tests', p.suite ? `${p.suite.tests} in suite ${p.suite.version}` : 'None yet'], ['Versions of the source', `${p.revisions.length}, the last from ${day(p.revisions[0].created_at)}`],
  ]
  return (
    <Panel title={p.name} actions={<Button onClick={() => go(`/modernize/${id}${next.tab && `/${next.tab}`}`)}>{next.label}</Button>}>
      <div className="p-4 space-y-4 text-sm"><Track states={STAGES.map((s) => states[s.id])} />
        <dl className="grid grid-cols-[9rem_1fr] gap-x-3 gap-y-2">{facts.map(([k, x]) => <div key={k} className="contents"><dt className="text-muted">{k}</dt><dd className="min-w-0 break-words">{x}</dd></div>)}</dl>
        {(a.unsupported.length > 0 || a.warnings.length > 0) && <ul className="text-warn font-medium list-disc pl-5">{[...a.unsupported.map((x) => `Uses ${x}, which cannot run here.`), ...a.warnings].map((x) => <li key={x}>{x}</li>)}</ul>}
        <p className="flex flex-wrap gap-x-4 gap-y-1">{[['source', 'Files and versions'], ['dependencies', 'Dependencies'], ['tests', 'Test data'], ['documents', 'Documents'], ['history', 'History']].map(([t, l]) => <Link key={t} className="text-accent underline" to={`/modernize/${id}/${t}`}>{l}</Link>)}</p>
      </div>
    </Panel>
  )
}
