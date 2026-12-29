// The five stages people see, and the 24 steps of the pipeline that belong to each.
import type { Pipeline, Project, ProjectRow, StageStatus } from './client'

export type StageId = 'understand' | 'knowledge' | 'convert' | 'verify' | 'finalize'
/** A part of a stage: its address, its name, whether only Advanced shows it at once, and the engine's own word for it. */
type Part = { tab: string; label: string; advanced?: boolean; term?: string }
export type Stage = { id: StageId; title: string; does: string; steps: string[]; parts: Part[] }

export const STAGES: Stage[] = [
  { id: 'understand', title: 'Understand', does: 'What the program does, what it needs, and how risky a change is.', steps: ['created', 'uploaded', 'analysis', 'dependencies', 'indexing', 'risk'],
    parts: [{ tab: 'understand', label: 'Summary', term: 'Semantic analysis, domain and risk' }, { tab: 'source', label: 'Source and copybooks' }, { tab: 'dependencies', label: 'Dependencies', term: 'Dependency graph' }] },
  { id: 'knowledge', title: 'Business rules', does: 'The rules in the code, each with its source lines, for an engineer to decide on.', steps: ['rules', 'model', 'review', 'context'],
    parts: [{ tab: 'rules', label: 'Rules' }, { tab: 'processes', label: 'Processes and decisions', term: 'Decision tables, workflow, data dictionary' }, { tab: 'policies', label: 'Policy check', term: 'Limits in documents against constants in the code' }, { tab: 'ask', label: 'Ask', term: 'Knowledge search: BM25 and semantic retrieval' }] },
  { id: 'convert', title: 'Convert', does: 'New code from the source and the approved rules.', steps: ['conversion'], parts: [{ tab: 'code', label: 'Code' }] },
  { id: 'verify', title: 'Test and verify', does: 'Both programs run on the same inputs. The original decides what is right.', steps: ['tests', 'compile', 'cobol', 'python', 'parity', 'diagnosis', 'correction', 'regeneration', 'regression'],
    parts: [{ tab: 'verify', label: 'Results', term: 'Behavior verification (parity engine)' }, { tab: 'tests', label: 'Test cases' }, { tab: 'failures', label: 'Failures and fixes', term: 'Failure diagnosis and suggested fixes (repair loop)' },
      { tab: 'comparison', label: 'Side by side', advanced: true, term: 'Parity engine: every test, comparison rules, new inputs, unusual runs' }, { tab: 'coverage', label: 'Coverage', advanced: true }, { tab: 'strength', label: 'Test strength', advanced: true, term: 'Mutation testing' },
      { tab: 'repairs', label: 'Repair history', advanced: true }, { tab: 'logs', label: 'Runtime details', advanced: true, term: 'Execution diagnostics' }] },
  { id: 'finalize', title: 'Review and finish', does: 'What is open, who decides, and the report to hand over.', steps: ['approval', 'documents', 'knowledge', 'done'],
    parts: [{ tab: 'approval', label: 'Decision' }, { tab: 'documents', label: 'Report and export' }, { tab: 'traceability', label: 'Traceability', advanced: true }, { tab: 'history', label: 'History', advanced: true, term: 'Audit trail' }] },
]

/** The stage a tab belongs to. The names of the tabs before the redesign are parts now, so old addresses still open. */
export const stageOf = (tab: string) => STAGES.find((s) => s.id === tab || s.parts.some((p) => p.tab === tab))
export const partOf = (tab: string) => { const s = stageOf(tab); return s?.parts.find((p) => p.tab === tab) ?? s?.parts[0] }

export type StageState = 'todo' | 'running' | 'waiting' | 'failed' | 'stale' | 'started' | 'done'
export const STATE_WORDS: Record<StageState, string> = { todo: 'Not started', running: 'Running', waiting: 'Needs an engineer', failed: 'Stopped', stale: 'Out of date', started: 'Started', done: 'Done' }

function fromSteps(of: StageStatus[]): StageState {
  if (of.includes('running')) return 'running'
  if (of.includes('failed') || of.includes('blocked')) return 'failed'
  if (of.includes('requires_review')) return 'waiting'
  if (of.includes('stale')) return 'stale'
  if (of.includes('completed')) return of.includes('pending') ? 'started' : 'done'
  return 'todo'
}

/** How far each stage is: from the pipeline's own steps, and from what exists when somebody works stage by stage. */
export function stageStates(p: Pick<Project, 'conversion' | 'parity' | 'approval'>, run: Pipeline | null): Record<StageId, StageState> {
  const byStep = Object.fromEntries((run?.stages ?? []).map((s) => [s.id, s.status]))
  const out = Object.fromEntries(STAGES.map((s) => [s.id, fromSteps(s.steps.map((x) => byStep[x] ?? 'pending'))])) as Record<StageId, StageState>
  const idle = (s: StageState) => s === 'todo' || s === 'done' || s === 'started'
  if (p.conversion && idle(out.convert)) out.convert = p.conversion.stale.length ? 'stale' : 'done'
  if (p.parity && idle(out.verify)) out.verify = p.parity.stale.length ? 'stale' : p.parity.metrics.all_match ? 'done' : 'failed'
  if (p.approval && idle(out.finalize)) out.finalize = !p.approval.valid ? 'stale' : p.approval.decision === 'approved' ? 'done' : 'waiting'
  return out
}

/** The same five states for a row of the project list, which knows only where the pipeline stands. */
export function rowStates(r: Pick<ProjectRow, 'status' | 'current_stage' | 'metrics' | 'approved' | 'moved'>): StageState[] {
  const at = STAGES.findIndex((s) => s.steps.includes(r.current_stage ?? ''))
  const here: StageState = r.status === 'running' ? 'running' : r.moved ? 'started' : r.status === 'waiting' ? 'waiting' : r.status === 'failed' || r.status === 'blocked' ? 'failed' : 'started'
  return STAGES.map((s, i) => {
    if (r.status === 'completed' || (s.id === 'finalize' && r.approved)) return 'done'
    if (r.status && i <= at) return i < at ? 'done' : here
    return s.id === 'verify' && r.metrics ? (r.metrics.all_match ? 'done' : 'failed') : 'todo'
  })
}

/** Whether the pipeline stands still, and whether something was decided or changed since, so that going on can help. */
export const halted = (run: Pipeline | null) => !!run && ['waiting', 'blocked', 'failed'].includes(run.status)
export const hasMoved = (run: Pipeline | null) => halted(run) && run!.stages.some((s) => s.id === run!.current_stage && s.status === 'stale')

export type Verdict = { text: 'Not started' | 'In progress' | 'Awaiting review' | 'Partially verified' | 'Verified for the executed test scope' | 'Blocked by unresolved issues'; tone: 'pass' | 'fail' | 'warn' | 'neutral' | 'accent' }

/** One status for a project. It is never better than what ran: "verified" needs every test to match and an approval that still counts. */
export function verdict(f: { status: string | null; approved: boolean; metrics: ProjectRow['metrics']; stopped?: boolean; moved?: boolean }): Verdict {
  if (f.stopped || (f.metrics && f.metrics.failed + f.metrics.execution_errors > 0) || f.status === 'blocked' || f.status === 'failed') return { text: 'Blocked by unresolved issues', tone: 'fail' }
  if (f.approved && f.metrics?.all_match) return { text: 'Verified for the executed test scope', tone: 'pass' }
  if (f.status === 'running') return { text: 'In progress', tone: 'accent' }
  if (f.status === 'waiting' && !f.moved) return { text: 'Awaiting review', tone: 'warn' }
  if (f.metrics) return f.metrics.passed ? { text: 'Partially verified', tone: 'warn' } : { text: 'Blocked by unresolved issues', tone: 'fail' }
  return f.status && f.status !== 'pending' ? { text: 'In progress', tone: 'accent' } : { text: 'Not started', tone: 'neutral' }
}
export const projectVerdict = (p: Project, run: Pipeline | null) => {
  const v = verdict({ moved: hasMoved(run), status: run?.pipeline_run_id ? run.status : null, approved: !!p.approval?.valid && p.approval.decision === 'approved', metrics: p.parity && !p.parity.stale.length ? p.parity.metrics : null, stopped: p.analysis.unsupported.length > 0 || p.analysis.unresolved.length > 0 })
  return v.text === 'Not started' && (p.conversion || p.suite) ? { text: 'In progress', tone: 'accent' } as Verdict : v
}

/** Why the pipeline stands still, in words, and which screen helps. */
export const HELP: Record<string, { why: string; tab: string; label: string }> = {
  dependencies: { why: 'Something the program needs is missing.', tab: 'source', label: 'Add what is missing' },
  analysis: { why: 'The program uses something that cannot run here.', tab: 'source', label: 'See what cannot run' },
  review: { why: 'Only somebody who knows the business can say whether these rules are right.', tab: 'rules', label: 'Review the rules' },
  conversion: { why: 'The conversion stopped.', tab: 'code', label: 'See the code' },
  tests: { why: 'The tests could not be made.', tab: 'tests', label: 'See the tests' },
  compile: { why: 'The original could not be compiled here.', tab: 'logs', label: 'See runtime details' },
  cobol: { why: 'The original could not run here.', tab: 'logs', label: 'See runtime details' },
  python: { why: 'The converted code could not run here.', tab: 'logs', label: 'See runtime details' },
  parity: { why: 'The two programs were not compared.', tab: 'verify', label: 'See the results' },
  correction: { why: 'Both programs ran and did not agree. Somebody has to choose what happens next.', tab: 'failures', label: 'Look at the failures' },
  approval: { why: 'The last word belongs to an engineer.', tab: 'approval', label: 'Decide' },
}

type Arm = { id: string; start: number | null; end: number | null; dead?: string }
/** Which outcomes of the program's conditions the tests ran, from the lines GnuCOBOL noted. Outcomes without a statement leave no trace. */
export function armsRun(branches: { id: string; line: number; condition: string; arms: Arm[] }[], hits: number[][]) {
  const all = new Set(hits.flat())
  const rows = branches.map((b) => ({ ...b, arms: b.arms.map((a) => ({ ...a, state: a.start == null ? 'unseen' : [...all].some((n) => n >= a.start! && n <= a.end!) ? 'ran' : a.dead ? 'dead' : 'missed' } as const)) }))
  const seen = rows.flatMap((r) => r.arms).filter((a) => a.state === 'ran' || a.state === 'missed')
  return { rows, ran: seen.filter((a) => a.state === 'ran').length, of: seen.length, lines: all }
}
