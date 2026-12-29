import { Component, Suspense, lazy, type ReactNode } from 'react'
import { Link, NavLink, Route, Routes, useLocation, useNavigate, useParams } from 'react-router'
import { USE_FIXTURES, api } from './api'
import Logo from './Logo'
import { LINES } from './recognised'
import { currentProject, mode, useAdvanced } from './saved'
import { useStore } from './store'
import { Button, Chip, ErrorPanel, SkeletonRows, buttonClass, wholePct } from './ui'
import { useAct } from './screens/modernize/parts'
import Dashboard from './screens/Dashboard'
import { useMe } from './SignIn'

// Everything behind the first screen is loaded when it is opened, and the code editor only with the screens that show one.
const editor = () => import('./monaco')
const Programs = lazy(() => import('./screens/Home'))
const Analysis = lazy(() => editor().then(() => import('./screens/Analysis')))
const Generate = lazy(() => editor().then(() => import('./screens/Generate')))
const Review = lazy(() => editor().then(() => import('./screens/Review')))
const Parity = lazy(() => editor().then(() => import('./screens/Parity')))
const Report = lazy(() => import('./screens/Report'))
const Portfolio = lazy(() => import('./screens/Portfolio'))
const Translate = lazy(() => editor().then(() => import('./screens/Translate')))
const Trace = lazy(() => editor().then(() => import('./screens/Trace')))
const Modernize = lazy(() => import('./screens/Modernize'))
const Projects = lazy(() => import('./screens/Projects'))
const Reviews = lazy(() => import('./screens/Reviews'))
const KnowledgeHome = lazy(() => import('./screens/KnowledgeHome'))
const Reports = lazy(() => import('./screens/Reports'))
const Activity = lazy(() => import('./screens/Activity'))
const Settings = lazy(() => import('./screens/Settings'))

type Page = { to: string; label: string; title?: string }
type Section = { to: string; label: string; note: string; pages: Page[] }
/** The sections, and the screens inside each. Every address from before the redesign is still here. */
export const SECTIONS: Section[] = [
  { to: '/', label: 'Dashboard', note: 'What needs attention', pages: [] },
  { to: '/projects', label: 'Projects', note: 'Your programs and samples', pages: [{ to: '/projects', label: 'Projects' }, { to: '/programs', label: 'Programs', title: 'Program registry: pick, upload and recognise a program' }, { to: '/portfolio', label: 'All programs', title: 'Portfolio' }] },
  { to: '/modernize', label: 'Modernize', note: 'Five guided stages', pages: [{ to: '/modernize', label: 'Current project' }, { to: '/reviews', label: 'Review queue' }, { to: '/translate', label: 'Convert code', title: 'Any of ten languages, checked by running both programs' }, { to: '/analysis', label: 'Test lab', title: 'Test one CardDemo program in depth: analysis, tests, review, verification' }] },
  { to: '/knowledge', label: 'Knowledge', note: 'Rules, documents, search', pages: [] },
  { to: '/reports', label: 'Reports', note: 'For deciding and checking', pages: [{ to: '/reports', label: 'Project report' }, { to: '/report', label: 'Program report', title: 'Evaluation and run report of the program in the Test lab' }, { to: '/portfolio', label: 'All programs' }] },
  { to: '/settings', label: 'Settings', note: 'AI, security, status', pages: [] },
  { to: '/activity', label: 'Activity', note: 'Who did what, and when', pages: [] },
]
/** The steps of the Test lab, which works on one CardDemo program. */
export const LAB = [['/analysis', 'Analysis'], ['/generate', 'Generate tests'], ['/review', 'Review'], ['/parity', 'Behavior verification'], ['/trace', 'Line by line']] as const
const under = (at: string, to: string) => at === to || (to !== '/' && at.startsWith(`${to}/`))
/** The section an address belongs to. */
export const sectionOf = (at: string) => SECTIONS.find((s) => under(at, s.to) || s.pages.some((p) => under(at, p.to))) ?? SECTIONS.find((s) => s.to === '/modernize' && LAB.some(([to]) => under(at, to))) ?? null

export default function App() {
  const s = useStore(), at = useLocation().pathname, here = sectionOf(at), project = currentProject.use()
  const inLab = LAB.some(([to]) => under(at, to))
  return (
    <div className="h-screen flex flex-col md:flex-row">
      <a href="#content" className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-surface focus:px-4 focus:py-2">Skip to the content</a>
      <nav className="md:w-[220px] shrink-0 bg-side text-side-text flex flex-col min-h-0" aria-label="Main">
        <Link to="/" className="h-14 shrink-0 px-5 flex items-center gap-3 md:border-b border-side-line whitespace-nowrap">
          <Logo className="w-7 h-6" /><span className="font-brand text-[15px] tracking-wide text-white">LEGACY GUARD</span>
        </Link>
        <ul className="flex md:block md:flex-1 overflow-auto [scrollbar-width:none] px-2 pb-1.5 md:py-3 md:space-y-1">{SECTIONS.map((x) => (
          <li key={x.to}><Link to={x.to === '/modernize' && project ? `/modernize/${project}` : x.to} aria-current={here === x ? 'page' : undefined} className={`block px-3 py-2 rounded-md whitespace-nowrap ${here === x ? 'bg-side-on text-white' : 'hover:bg-side-on'}`}>
            <span className={`block text-[15px] leading-5 ${here === x ? 'font-semibold' : 'font-medium'}`}>{x.label}</span><span className="hidden md:block text-xs leading-4 mt-0.5 text-side-text">{x.note}</span></Link></li>))}</ul>
        <p className="hidden md:flex justify-between text-xs border-t border-side-line px-5 py-3"><span>Engine</span><span className="font-mono text-white">{s.health ? `GnuCOBOL ${s.health.cobc_version.replace(/^cobc \(GnuCOBOL\) /, '').replace(/\.0$/, '')}` : '-'}</span></p>
      </nav>
      <div className="flex-1 min-w-0 min-h-0 flex flex-col">
        <TopBar pages={here?.pages ?? []} project={project} inLab={inLab} />
        {(inLab || at === '/report') && <LabBar />}
        <main id="content" className="relative flex-1 min-w-0 overflow-auto">
          {s.healthError && <div className="p-3"><ErrorPanel error={s.healthError} onRetry={s.refreshHealth} /></div>}
          <Caught key={at}><Suspense fallback={<div className="p-8" role="status" aria-label="Loading"><SkeletonRows /></div>}><Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/projects" element={<Projects />} />
            <Route path="/programs" element={<Programs />} />
            <Route path="/analysis" element={<NeedsModule><Analysis /></NeedsModule>} />
            <Route path="/generate" element={<NeedsModule><Generate /></NeedsModule>} />
            <Route path="/review" element={<NeedsModule><Review /></NeedsModule>} />
            <Route path="/parity" element={<NeedsModule><Parity /></NeedsModule>} />
            <Route path="/trace" element={<NeedsModule><Trace key={s.currentId} /></NeedsModule>} />
            <Route path="/report" element={<Report />} />
            <Route path="/portfolio" element={<Portfolio />} />
            <Route path="/knowledge" element={<KnowledgeHome />} />
            <Route path="/knowledge/:view" element={<KnowledgeHome />} />
            <Route path="/translate" element={<Translate />} />
            <Route path="/modernize" element={<Modernize />} />
            <Route path="/modernize/:id" element={<Modernize />} />
            <Route path="/modernize/:id/:tab" element={<Modernize />} />
            <Route path="/reviews" element={<Reviews />} />
            <Route path="/reports" element={<Reports />} />
            <Route path="/settings" element={<Settings />} />
            <Route path="/settings/:part" element={<Settings />} />
            <Route path="/activity" element={<Activity />} />
            <Route path="*" element={<Nowhere />} />
          </Routes></Suspense></Caught>
        </main>
      </div>
    </div>
  )
}

/** A screen that breaks, or whose code cannot be fetched, says so and leaves the rest usable. */
class Caught extends Component<{ children: ReactNode }, { error: unknown }> {
  state = { error: null as unknown }
  static getDerivedStateFromError(error: unknown) { return { error } }
  render() {
    if (!this.state.error) return this.props.children
    return <div className="p-8 space-y-3 max-w-2xl" role="alert"><h1 className="text-2xl">This screen could not be shown</h1><p>Your data on the server is untouched. If a new version was just installed, loading the page again helps.</p><pre className="font-mono text-[13px] text-fail whitespace-pre-wrap">{String(this.state.error)}</pre><Button onClick={() => window.location.reload()}>Load the page again</Button></div>
  }
}

function Nowhere() {
  const { '*': path } = useParams()
  return <div className="p-8 space-y-2"><h1 className="text-2xl">There is no page called /{path}</h1><p><Link className="text-accent underline" to="/">Go to the Dashboard</Link></p></div>
}

function NeedsModule({ children }: { children: ReactNode }) {
  const s = useStore()
  const { busy, err, act } = useAct(() => {})
  const id = s.currentId, info = s.modules.find((m) => m.id === id)
  const load = () => act('load', async () => { await api.loadSample(id); s.setLoaded((await api.source()).source, true) })
  if (!s.moduleLoaded) return (
    <div className="p-8 space-y-4 max-w-2xl"><h1 className="text-2xl">The Test lab works on one CardDemo program</h1>
      <p className="text-muted">It writes tests for the program, measures how much of it they reach, and checks translations against it. {info?.status === 'ready' ? `${id} is chosen but not loaded.` : `${id} is chosen, and it cannot be loaded here.`}</p>
      <div className="flex flex-wrap gap-3">{info?.status === 'ready' && <Button disabled={!!busy} onClick={load}>{busy ? 'Loading and compiling…' : `Load ${id}`}</Button>}<Link className={buttonClass('secondary')} to="/programs">Choose another program</Link></div><ErrorPanel error={err} /></div>)
  if (!s.source) return <div className="p-8 text-muted">Loading the COBOL source…</div>
  return <>{children}</>
}

/** The screens of the open section, how much detail is shown, and whether the server is there. */
function TopBar({ pages, project, inLab }: { pages: Page[]; project: string; inLab: boolean }) {
  const { health, healthError, ai } = useStore(), advanced = useAdvanced(), me = useMe()
  const bad = health && (health.backend_problem ?? (ai === 'Gemini' && !health.gemini_key_loaded && 'API key missing'))
  return (
    <header className="min-h-14 shrink-0 bg-surface border-b border-line px-4 lg:px-8 flex flex-wrap items-center gap-x-4 gap-y-1">
      <nav aria-label="Section" className="flex overflow-x-auto [scrollbar-width:none] self-stretch max-w-full">{pages.map((p) => <NavLink key={p.to} title={p.title} to={p.to === '/modernize' && project ? `/modernize/${project}` : p.to} className={({ isActive }) => `px-3 min-h-12 flex items-center text-sm whitespace-nowrap border-b-[3px] ${isActive || (p.to === '/analysis' && inLab) ? 'border-accent text-accent font-semibold' : 'border-transparent text-muted hover:text-ink'}`}>{p.label}</NavLink>)}</nav>
      <span className="flex-1" />
      <div className="flex flex-wrap items-center gap-2 py-1.5">
        {ai === 'Ollama' && <Chip tone="accent" title={health?.models?.generation}>Local model</Chip>}
        {bad && <Chip tone="fail" title={bad}>{ai === 'Ollama' ? 'Local model not ready' : 'API key missing'}</Chip>}
        {USE_FIXTURES && <Chip tone="accent">Fixture data, not live</Chip>}
        {health?.simulate_429 && <Chip tone="warn">429 failure demo on</Chip>}
        {health?.replay_mode && <Chip tone="warn">Replay mode</Chip>}
        <Link to="/settings/status">{healthError ? <Chip tone="fail">Server not reachable</Chip> : health && <Chip tone="pass">Server online</Chip>}</Link>
        <div role="group" aria-label="Detail" className="inline-flex border border-rule rounded-md overflow-hidden">{(['simple', 'advanced'] as const).map((m) => <button key={m} aria-pressed={advanced === (m === 'advanced')} title={m === 'simple' ? 'What is needed for the next step' : 'Every technical part of a stage'} onClick={() => mode.set(m)} className={`h-8 px-3 text-[13px] font-semibold ${advanced === (m === 'advanced') ? 'bg-ink text-surface' : 'bg-surface text-muted hover:bg-elevated'}`}>{m === 'simple' ? 'Simple' : 'Advanced'}</button>)}</div>
        {me.id && <span className="flex items-center gap-2 text-sm"><b title="Signed in as">{me.id}</b><button className="text-accent underline" onClick={me.signOut}>Sign out</button></span>}
      </div>
    </header>
  )
}

/** The Test lab: which program, its steps, and how much of it the tests reach. */
function LabBar() {
  const s = useStore(), go = useNavigate(), { job, coverage, currentId, source, analysis } = s
  // While a job runs, its own live figures; otherwise every test there is, those written by hand included.
  const now = job?.status === 'running' || job?.status === 'queued' || !coverage?.tests ? job : coverage
  const title = now === coverage && coverage ? `Reached by ${coverage.tests} tests${coverage.by_hand ? `, ${coverage.by_hand} written by hand` : ''}` : undefined
  const lines = source ? source.replace(/\n$/, '').split('\n').length : LINES[currentId]
  const arms = analysis?.branches.reduce((n, b) => n + b.arms.length, 0)
  const done: Record<string, boolean> = { '/analysis': !!analysis, '/generate': job?.status === 'done', '/review': s.accepted > 0, '/parity': !!s.parity }
  return (
    <div className="shrink-0 bg-surface border-b border-line px-4 lg:px-8 flex items-center gap-x-4 overflow-x-auto [scrollbar-width:none] whitespace-nowrap text-sm">
      <button className="py-2" onClick={() => go('/programs')} title="Choose another program"><Chip tone="accent">{currentId}</Chip>{!s.moduleLoaded && <span className="text-muted ml-2">not loaded</span>}</button>
      <nav aria-label="Test lab" className="flex">{LAB.map(([to, label]) => <NavLink key={to} to={to} className={({ isActive }) => `px-2.5 py-2 ${isActive ? 'text-accent font-semibold' : 'text-muted hover:text-ink'}`}>{label}{done[to] && <span className="text-pass"> <span aria-hidden="true">✓</span><span className="sr-only">done</span></span>}</NavLink>)}<NavLink to="/report" className={({ isActive }) => `px-2.5 py-2 ${isActive ? 'text-accent font-semibold' : 'text-muted hover:text-ink'}`}>Report</NavLink></nav>
      <span className="flex-1" />
      <span className="font-mono text-[13px] text-muted py-2" title={title}>{[lines && `${lines} lines`, arms && `${arms} branch arms`, now?.line_pct != null && `${wholePct(now.line_pct)} of lines covered`, now?.arm_pct != null && `${wholePct(now.arm_pct)} of arms covered`].filter(Boolean).join(', ')}</span>
    </div>
  )
}
