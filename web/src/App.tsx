import { useState, type ReactNode } from 'react'
import { Link, NavLink, Route, Routes, useLocation } from 'react-router'
import { USE_FIXTURES, api } from './api'
import Logo from './Logo'
import { LINES } from './recognised'
import { useStore } from './store'
import { Button, Chip, ErrorPanel, buttonClass, wholePct } from './ui'
import Home from './screens/Home'
import AnalysisScreen from './screens/Analysis'
import Generate from './screens/Generate'
import Review from './screens/Review'
import Parity from './screens/Parity'
import Report from './screens/Report'
import Portfolio from './screens/Portfolio'
import Translate from './screens/Translate'
import Trace from './screens/Trace'
import Modernize from './screens/Modernize'
import Activity from './screens/Activity'
import Knowledge from './knowledge/Knowledge'
import { useMe } from './SignIn'

export default function App() {
  const [about, setAbout] = useState(false)
  const s = useStore(), me = useMe()
  const a = s.analysis, job = s.job, par = s.parity
  const steps: { to: string; label: string; done: boolean; proof: string }[] = [
    { to: '/', label: 'Load module', done: s.moduleLoaded, proof: s.moduleLoaded ? `${s.currentId} compiled` : 'Not loaded' },
    { to: '/analysis', label: 'Analysis', done: !!a, proof: a ? `${a.paragraphs.length} para · ${a.branches.length} branches` : 'Parser and AI model' },
    { to: '/generate', label: 'Generate tests', done: job?.status === 'done', proof: job ? job.arm_pct == null ? 'No branches in this program' : `${wholePct(job.arm_pct)} of arms covered` : 'Not started' },
    { to: '/review', label: 'Review', done: s.accepted > 0, proof: s.accepted ? `${s.accepted} tests accepted` : 'No tests accepted' },
    { to: '/parity', label: 'Parity check', done: !!par, proof: par ? `${par.translation === 'bug' ? 'Bug build' : 'Correct build'}: ${par.tests_passed}/${par.tests_run} match` : 'Not run' },
    { to: '/report', label: 'Report', done: s.reportReady || s.accepted > 0, proof: s.coverage?.tests ? `Covers ${s.coverage.tests} tests` : s.reportReady ? 'Evaluation loaded' : 'No tests yet' },
  ]
  const modernize = <Step to="/modernize" label="Modernize" proof="Rules, code, tests, approval" square within />
  return (
    <div className="h-screen flex flex-col md:flex-row">
      <nav className="md:w-[264px] shrink-0 bg-side text-side-text flex flex-col min-h-0" aria-label="Steps">
        <Link to="/" className="h-14 shrink-0 px-6 flex items-center gap-4 md:border-b border-side-line whitespace-nowrap">
          <Logo className="w-7 h-6" /><span className="font-brand text-[17px] tracking-wide text-[#f8f0ea]">LEGACY GUARD</span>
        </Link>
        <div className="flex md:block md:flex-1 md:min-h-0 overflow-auto [scrollbar-width:none] md:px-2.5 md:py-3 md:short:py-2">
          <p className="hidden md:block text-[11px] font-semibold tracking-[0.12em] pb-2">WORKFLOW</p>
          {/* A narrow window shows only the start of this row, so Modernize comes first there */}
          <div className="md:hidden">{modernize}</div>
          <ol className="flex md:block md:space-y-1 md:short:space-y-0">
            {steps.map((st) => <li key={st.to}><Step {...st} /></li>)}
          </ol>
          <div className="flex md:block md:space-y-1 md:short:space-y-0 md:mt-1.5 md:pt-1.5 md:border-t border-side-line">
            <Step to="/trace" label="Line by line" proof="Coverage in the source" square />
            <Step to="/knowledge" label="Knowledge" proof="Rules, risk, search" square />
            <Step to="/portfolio" label="All programs" proof={s.modules.length ? `${s.modules.length} programs` : 'CardDemo and yours'} square />
            <div className="hidden md:block">{modernize}</div>
            <Step to="/translate" label="Convert code" proof="Multi-language tool" square />
            <Step to="/activity" label="Activity" proof="Who did what, and when" square />
          </div>
        </div>
        <div className="md:border-t border-side-line px-4 py-2 md:py-3.5 md:short:py-2 space-y-2.5 md:short:space-y-1.5">
          <p className="hidden md:flex justify-between text-xs"><span>Engine</span><span className="font-mono text-[#f8f0ea]">{s.health ? `GnuCOBOL ${s.health.cobc_version.replace(/^cobc \(GnuCOBOL\) /, '').replace(/\.0$/, '')}` : '-'}</span></p>
          {me.id && <p className="flex justify-between gap-3 text-sm"><b className="text-[#f8f0ea] truncate" title="Signed in as">{me.id}</b><button onClick={me.signOut} className="underline whitespace-nowrap hover:text-white">Sign out</button></p>}
          <button onClick={() => setAbout(true)} className="w-full h-8 px-3 rounded-md border border-side-line text-left text-sm font-medium text-[#f8f0ea] whitespace-nowrap hover:bg-side-on">About and settings</button>
        </div>
      </nav>
      <div className="flex-1 min-w-0 min-h-0 flex flex-col">
        <StatusBar />
        <main className="relative flex-1 min-w-0 overflow-auto">
          {s.healthError && <div className="p-3"><ErrorPanel error={s.healthError} onRetry={s.refreshHealth} /></div>}
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/analysis" element={<NeedsModule><AnalysisScreen /></NeedsModule>} />
            <Route path="/generate" element={<NeedsModule><Generate /></NeedsModule>} />
            <Route path="/review" element={<NeedsModule><Review /></NeedsModule>} />
            <Route path="/parity" element={<NeedsModule><Parity /></NeedsModule>} />
            <Route path="/trace" element={<NeedsModule><Trace key={s.currentId} /></NeedsModule>} />
            <Route path="/report" element={<Report />} />
            <Route path="/portfolio" element={<Portfolio />} />
            <Route path="/knowledge" element={<Knowledge key={s.currentId} />} />
            <Route path="/translate" element={<Translate />} />
            <Route path="/activity" element={<Activity />} />
            <Route path="/modernize" element={<Modernize />} />
            <Route path="/modernize/:id" element={<Modernize />} />
            <Route path="/modernize/:id/:tab" element={<Modernize />} />
          </Routes>
        </main>
      </div>
      {about && <About onClose={() => setAbout(false)} />}
    </div>
  )
}

/** One line of the side menu. The marker is filled when the step is done, and crimson on the open screen. */
function Step({ to, label, proof, done, square, within }: { to: string; label: string; proof: string; done?: boolean; square?: boolean; within?: boolean }) {
  return (
    <NavLink to={to} end={!within} className={({ isActive }) =>
      `flex items-start gap-3 px-3 py-2 md:short:py-1 whitespace-nowrap rounded-md border-l-[3px] ${isActive ? 'bg-side-on border-accent text-white' : 'border-transparent hover:bg-side-on'}`}>
      {({ isActive }) => <>
        <span className={`w-2.5 h-2.5 mt-1 shrink-0 border-[1.5px] ${square ? 'rounded-[2px]' : 'rounded-full'} ${isActive ? 'bg-accent border-accent' : `border-current ${done ? 'bg-current' : ''}`}`}
          {...(done == null ? { 'aria-hidden': true } : { role: 'img', 'aria-label': done ? 'done' : 'not done' })} />
        <span className="min-w-0"><span className={`block text-[15px] leading-5 ${isActive ? 'font-semibold' : 'font-medium'}`}>{label}</span><span className={`hidden md:block text-xs leading-4 mt-0.5 md:short:mt-0 text-side-text truncate max-w-48 ${square ? 'md:short:hidden' : ''}`} title={proof}>{proof}</span></span>
      </>}
    </NavLink>
  )
}

function NeedsModule({ children }: { children: ReactNode }) {
  const s = useStore()
  if (!s.moduleLoaded) return <div className="p-10 text-muted">No module loaded. <NavLink to="/" className="text-accent underline">Load the sample to begin.</NavLink></div>
  if (!s.source) return <div className="p-8 text-muted">Loading the COBOL source…</div>
  return <>{children}</>
}

/** The strip on top: which program, how big it is, and how much of it the tests reach. */
function StatusBar() {
  const { health, healthError, ai, job, coverage, moduleLoaded, currentId, modules, source, analysis, reportReady } = useStore()
  const at = useLocation().pathname
  // While a job runs, its own live figures; otherwise every test there is, those written by hand included.
  const now = job?.status === 'running' || job?.status === 'queued' || !coverage?.tests ? job : coverage
  const title = now === coverage && coverage ? `Reached by ${coverage.tests} tests${coverage.by_hand ? `, ${coverage.by_hand} written by hand` : ''}` : undefined
  const bad = health && (health.backend_problem ?? (ai === 'Gemini' && !health.gemini_key_loaded && 'API key missing'))
  const all = at === '/portfolio', log = at === '/activity', own = log || at.startsWith('/modernize') // these are not about the module loaded on Home
  const lines = source ? source.replace(/\n$/, '').split('\n').length : LINES[currentId]
  const arms = analysis?.branches.reduce((n, b) => n + b.arms.length, 0)
  const facts: { text: string; title?: string; good?: boolean }[] = own ? [] : all
    ? [{ text: `${modules.filter((m) => m.status === 'ready').length} run on GnuCOBOL` }]
    : [
        ...(lines ? [{ text: `${lines} lines` }] : []),
        ...(arms ? [{ text: `${arms} branch arms` }] : []),
        ...(now?.line_pct != null ? [{ text: `${wholePct(now.line_pct)} of lines covered`, title, good: true }] : []),
        ...(now?.arm_pct != null ? [{ text: `${wholePct(now.arm_pct)} of arms covered`, title, good: true }] : []),
      ]
  return (
    <header className="h-14 shrink-0 bg-surface border-b border-line px-4 lg:px-7 flex items-center gap-4 overflow-x-auto [scrollbar-width:none] whitespace-nowrap">
      <span className="text-[11px] font-semibold tracking-[0.1em] text-muted">{log ? 'ACTIVITY' : own ? 'MODERNIZE' : all ? 'PORTFOLIO' : 'MODULE'}</span>
      {own ? null : all ? <Chip tone="accent">{modules.length} programs</Chip> : <Chip tone="accent" title={moduleLoaded ? 'Loaded and compiled' : 'Not loaded yet'}>{currentId}</Chip>}
      {!all && !own && !moduleLoaded && <span className="text-sm text-muted">not loaded</span>}
      {facts.map((f) => <span key={f.text} title={f.title} className={`pl-4 border-l border-line font-mono text-[13px] font-medium ${f.good ? 'text-pass' : ''}`}>{f.text}</span>)}
      <span className="flex-1" />
      {ai === 'Ollama' && <Chip tone="accent" title={health?.models?.generation}>Local model</Chip>}
      {bad && <Chip tone="fail" title={bad}>{ai === 'Ollama' ? 'Local model not ready' : 'API key missing'}</Chip>}
      {USE_FIXTURES && <Chip tone="accent">Fixture data, not live</Chip>}
      {health?.simulate_429 && <Chip tone="warn">429 failure demo on</Chip>}
      {health?.replay_mode && <Chip tone="warn">Replay mode</Chip>}
      {healthError ? <Chip tone="fail">● Server not reachable</Chip> : health && <Chip tone="pass">● {at === '/report' && reportReady ? 'Evaluation loaded' : 'GnuCOBOL online'}</Chip>}
      {all ? <a className={buttonClass('secondary')} href={api.portfolioPdfUrl()} download>Download as PDF</a> : !own && at !== '/report' && <Link className={buttonClass('secondary')} to="/report">View report</Link>}
    </header>
  )
}

function About({ onClose }: { onClose: () => void }) {
  const { health, ai, refreshHealth, job } = useStore()
  const [err, setErr] = useState<unknown>(null)
  const toggle = () => api.setReplay(!health?.replay_mode).then(refreshHealth).catch(setErr)
  const rows = [
    ['Analysis', 'One-line purpose per paragraph, a plain-English rule per branch arm, the purpose of each file. Line numbers come from the parser; line claims by the model are checked.', health?.models?.analysis],
    ['Test generation', 'Test INPUTS as JSON field values aimed at target arms. Never expected outputs: GnuCOBOL produces those.', health?.models?.generation],
    ['Repair loop', 'Uncovered arms and failed attempts go back to the model, up to 4 rounds. Then up to 2 rounds ask for inputs that expose changes to the translation no test noticed.', health?.models?.generation],
    ['Baseline (evaluation only)', 'One-shot: 10 tests with guessed outputs, scored field by field against GnuCOBOL.', health?.models?.generation],
  ]
  return (
    <div className="fixed inset-0 bg-ink/30 flex items-center justify-center z-50" onClick={onClose}>
      <div className="bg-surface border border-line w-[720px] max-w-[95vw] max-h-[85vh] overflow-auto" onClick={(e) => e.stopPropagation()}>
        <header className="flex items-center px-4 py-3 border-b border-line"><h2 className="font-semibold flex-1">About LegacyGuard</h2><Button variant="secondary" onClick={onClose}>Close</Button></header>
        <div className="p-4 space-y-4">
          <div>
            <h3 className="font-semibold text-sm mb-2">Where {ai} is used</h3>
            <table className="data"><thead><tr><th>Task</th><th>What {ai} does</th><th>Model</th></tr></thead>
              <tbody>{rows.map(([t, d, m]) => <tr key={t}><td className="font-medium">{t}</td><td>{d}</td><td className="font-mono">{m ?? '-'}</td></tr>)}</tbody></table>
            <p className="text-sm text-muted mt-2">{ai === 'Ollama' && 'The model runs on this machine or its private network; no source code goes to a cloud service. '}The API key stays in the server's .env file. This page only ever sees whether a key is loaded.</p>
          </div>
          <p className="font-mono text-sm text-muted">GnuCOBOL {health?.cobc_version.replace(/^cobc \(GnuCOBOL\) /, '') ?? '-'}. {ai === 'Ollama' ? `Ollama ${health?.backend_problem ? 'not ready: ' + health.backend_problem : 'ready'}` : `API key ${health ? (health.gemini_key_loaded ? 'loaded' : 'missing') : '-'}`}. Model calls today {health?.gemini_calls_today ?? '-'}. {job ? `Round ${job.round} of ${job.max_rounds}.` : ''}</p>
          {health?.debug && <div>
            <h3 className="font-semibold text-sm mb-2">Replay mode</h3>
            <div className="flex items-center gap-3">
              <Button variant={health?.replay_mode ? 'primary' : 'secondary'} onClick={toggle}>{health?.replay_mode ? 'Replay mode is ON - turn off' : 'Replay mode is OFF - turn on'}</Button>
              <span className="text-sm text-muted">When on, only saved replies are used and an amber badge shows in the status bar.</span>
            </div>
            <div className="mt-2"><ErrorPanel error={err} /></div>
          </div>}
          <div className="text-sm">
            <h3 className="font-semibold mb-1">Documentation</h3>
            <a className="text-accent underline" href="https://github.com/aws-samples/aws-mainframe-modernization-carddemo" target="_blank" rel="noreferrer">AWS CardDemo sample (Apache-2.0)</a>
            {'. '}README.md in the repository root: setup, models, where AI is used, sample licence.
            <p className="text-muted mt-2">The Render deployment is a demo host, not a production service.</p>
          </div>
        </div>
      </div>
    </div>
  )
}
