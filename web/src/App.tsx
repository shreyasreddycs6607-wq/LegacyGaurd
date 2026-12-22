import { useState, type ReactNode } from 'react'
import { NavLink, Route, Routes } from 'react-router'
import { USE_FIXTURES, api } from './api'
import { useStore } from './store'
import { Button, Chip, ErrorPanel } from './ui'
import Home from './screens/Home'
import AnalysisScreen from './screens/Analysis'
import Generate from './screens/Generate'
import Review from './screens/Review'
import Parity from './screens/Parity'
import Report from './screens/Report'
import Portfolio from './screens/Portfolio'

export default function App() {
  const [about, setAbout] = useState(false)
  const s = useStore()
  const a = s.analysis, job = s.job, par = s.parity
  const steps: { to: string; label: string; done: boolean; proof: string }[] = [
    { to: '/', label: 'Load module', done: s.moduleLoaded, proof: s.moduleLoaded ? `${s.currentId} compiled` : 'Not loaded' },
    { to: '/analysis', label: 'Analysis', done: !!a, proof: a ? `${a.paragraphs.length} paragraphs, ${a.branches.length} branches` : 'Parser and AI model' },
    { to: '/generate', label: 'Generate tests', done: job?.status === 'done', proof: job ? job.arm_pct == null ? 'No branches in this program' : `${job.arm_pct.toFixed(0)}% of arms covered` : 'Not started' },
    { to: '/review', label: 'Review', done: s.accepted > 0, proof: s.accepted ? `${s.accepted} tests accepted` : 'No tests accepted' },
    { to: '/parity', label: 'Parity check', done: !!par, proof: par ? `${par.translation === 'bug' ? 'Bug build' : 'Correct build'}: ${par.tests_passed}/${par.tests_run} match` : 'Not run' },
    { to: '/report', label: 'Report', done: s.reportReady, proof: s.reportReady ? 'Evaluation loaded' : 'Needs eval.py' },
  ]
  return (
    <div className="h-screen flex flex-col">
      <StatusBar />
      <div className="flex flex-1 min-h-0">
        <nav className="w-52 shrink-0 bg-surface border-r-2 border-rule flex flex-col py-3" aria-label="Steps">
          <ol>
            {steps.map((st) => (
              <li key={st.to}>
                <NavLink to={st.to} end className={({ isActive }) =>
                  `flex items-center gap-3 px-4 py-3 text-[17px] font-display font-semibold ${isActive ? 'bg-ink text-page' : 'text-ink hover:bg-page'}`}>
                  <span className={`w-2.5 h-2.5 rounded-full shrink-0 ${st.done ? 'bg-pass' : 'border-2 border-current opacity-40'}`} aria-label={st.done ? 'done' : 'not done'} />
                  {st.label}
                </NavLink>
              </li>
            ))}
          </ol>
          <NavLink to="/portfolio" className={({ isActive }) =>
            `mt-4 mx-3 px-3 py-2.5 rounded-[4px] border-2 text-[16px] font-display font-semibold ${isActive ? 'bg-ink text-page border-ink' : 'border-rule text-ink hover:bg-page'}`}>
            All programs
          </NavLink>
          <div className="flex-1" />
          <button onClick={() => setAbout(true)} className="text-left px-4 py-3 text-sm font-semibold text-muted hover:text-ink">About and settings</button>
        </nav>
        <main className="flex-1 min-w-0 overflow-auto">
          {s.healthError && <div className="p-3"><ErrorPanel error={s.healthError} onRetry={s.refreshHealth} /></div>}
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/analysis" element={<NeedsModule><AnalysisScreen /></NeedsModule>} />
            <Route path="/generate" element={<NeedsModule><Generate /></NeedsModule>} />
            <Route path="/review" element={<NeedsModule><Review /></NeedsModule>} />
            <Route path="/parity" element={<NeedsModule><Parity /></NeedsModule>} />
            <Route path="/report" element={<Report />} />
            <Route path="/portfolio" element={<Portfolio />} />
          </Routes>
        </main>
      </div>
      {about && <About onClose={() => setAbout(false)} />}
    </div>
  )
}

function NeedsModule({ children }: { children: ReactNode }) {
  const s = useStore()
  if (!s.moduleLoaded) return <div className="p-10 text-muted">No module loaded. <NavLink to="/" className="text-accent underline">Load the sample to begin.</NavLink></div>
  if (!s.source) return <div className="p-8 text-muted">Loading the COBOL source…</div>
  return <>{children}</>
}

function StatusBar() {
  const { health, ai, job, moduleLoaded, currentId } = useStore()
  const Cov = ({ k, pct }: { k: string; pct?: number }) => (
    <div className="flex items-baseline gap-2 px-5 border-l border-line whitespace-nowrap self-center">
      <span className={`font-display text-3xl font-bold tnum leading-none ${pct != null ? 'text-pass' : 'text-rule'}`}>{pct != null ? `${pct.toFixed(0)}%` : '-'}</span>
      <span className="text-muted text-sm font-medium">{k}</span>
    </div>
  )
  const bad = health && (health.backend_problem ?? (ai === 'Gemini' && !health.gemini_key_loaded && 'API key missing'))
  return (
    <header className="h-14 shrink-0 bg-surface border-b-2 border-rule flex items-stretch overflow-x-auto [scrollbar-width:none]">
      <div className="w-52 shrink-0 px-4 border-r-2 border-rule flex items-center">
        <span className="font-display font-bold tracking-tight text-[21px]">Legacy Guard</span>
      </div>
      <div className="px-5 flex items-center font-mono text-sm font-semibold whitespace-nowrap">{moduleLoaded ? currentId : 'No module'}</div>
      <Cov k="lines" pct={job?.line_pct} />
      <Cov k="branch arms" pct={job?.arm_pct ?? undefined} />
      <div className="flex-1" />
      <div className="px-4 flex items-center gap-2">
        {ai === 'Ollama' && <Chip tone="accent" title={health?.models?.generation}>Local model</Chip>}
        {bad && <Chip tone="fail" title={bad}>{ai === 'Ollama' ? 'Local model not ready' : 'API key missing'}</Chip>}
        {USE_FIXTURES && <Chip tone="accent">Fixture data, not live</Chip>}
        {health?.simulate_429 && <Chip tone="warn">429 failure demo on</Chip>}
        {health?.replay_mode && <Chip tone="warn">Replay mode</Chip>}
      </div>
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
      <div className="bg-surface border border-line w-[720px] max-h-[85vh] overflow-auto" onClick={(e) => e.stopPropagation()}>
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
