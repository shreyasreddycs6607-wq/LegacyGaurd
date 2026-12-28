// One typed client for the LegacyGuard API (shapes: docs/contracts.md).
// VITE_USE_FIXTURES=1 serves web/fixtures/*.json instead of the live API.
import analysisFx from '../fixtures/analysis.json'
import healthFx from '../fixtures/health.json'
import jobFx from '../fixtures/job.json'
import parityBugFx from '../fixtures/parity_bug.json'
import parityOkFx from '../fixtures/parity_correct.json'
import reportFx from '../fixtures/report.json'
import testsFx from '../fixtures/tests.json'
import sourceFx from '../../samples/CBACT04C.cbl?raw'

export const API_BASE: string = import.meta.env.VITE_API_BASE ?? 'http://localhost:8000'
export const USE_FIXTURES = import.meta.env.VITE_USE_FIXTURES === '1'
/** The module every call targets. Changed by the store when the engineer picks another module. */
export const moduleRef = { id: 'CBACT04C' }
export type ModuleStatus = 'ready' | 'subroutine' | 'unsupported' | 'failed'
export type ModuleInfo = { id: string; name: string; status: ModuleStatus; reason: string }

// ---------- shapes ----------
export type ErrorCode = 'invalid_input' | 'compile_error' | 'gemini_unavailable' | 'replay_miss' | 'not_found' | 'network'
export type Health = {
  gemini_key_loaded: boolean; backend?: string; backend_problem?: string | null; cobc_version: string; replay_mode: boolean; gemini_calls_today: number
  simulate_429?: boolean; debug?: boolean; models?: { analysis: string; generation: string }
}
export type Arm = { id: string; start: number | null; end: number | null; rule: string; verified: boolean; dead?: string }
export type Branch = { id: string; kind: string; line: number; condition: string; arms: Arm[] }
export type Paragraph = { name: string; start: number; end: number; purpose: string; verified: boolean }
export type FileInfo = { key: string; copybook: string | null; org: string; mode: string; purpose: string; record_length?: number | null }
export type Analysis = { module: string; paragraphs: Paragraph[]; branches: Branch[]; files: FileInfo[]; model?: string; gemini_error?: string | null }
export type Round = { round: number; targets: string[]; tests: number; verified: number; encode_errors: number; line_pct: number; arm_pct: number }
export type Job = {
  job_id?: string; status: 'queued' | 'running' | 'done' | 'failed'; round: number; max_rounds: number
  line_pct: number; arm_pct: number | null; stop_reason: string | null; log: string[]; mutation?: { caught: number; mutants: number }
  rounds?: Round[]; model?: string; error?: string | null
  lines_hit?: number[]; executable?: number[]; arms_covered?: string[]; gemini_calls?: number
}
export type JobSummary = Pick<Job, 'status' | 'line_pct' | 'arm_pct' | 'stop_reason'> & { job_id: string; created_at: string }
export type Record_ = Record<string, string | number>
export type RunResult = {
  test_id: string; run_id: string; rc: number; duration_ms: number
  outputs: Record<string, Record_[]>
  lines_hit: number[]; arms_hit: string[]; stdout: string; error: string | null
}
export type TestCase = {
  id: string; module: string; round: number; target_arm: string; rationale: string
  inputs: Record<string, Record_[] | string>; status: 'verified' | 'unverified'; decision: 'pending' | 'accepted' | 'rejected'
  provenance: { model?: string | null; source?: string; prompt_sha256?: string; created_at?: string; round?: number; job_id?: string; run_id?: string | null }
  edits?: number; review_seconds?: number | null; sensitive?: boolean; run: RunResult | null
}
export type Diff = { test_id: string; file: string; record: number | null; field: string; expected: string; actual: string }
/** A translation in a language other than Python. `bug` is the one line changed in its version with a planted bug. */
export type Language = { id: string; name: string; file: string; ready: boolean; reason: string; source: string; bug: { line: number; original: string; changed: string } }
export type ParityReport = { translation: 'correct' | 'bug'; language?: string; tests_run: number; tests_passed: number; diffs: Diff[]; note: string; not_compared?: number }
/** The accepted tests on the original compiled with one setting changed at a time. */
export type Drift = { tests: number; settings: { name: string; what: string; flag: string; tests: string[]; example: Diff | null; problem: string | null }[] }
/** The translation on random new inputs that no accepted test holds. */
export type FreshResult = { tests_run: number; tests_passed: number; seed: number; diffs: Diff[]; smallest: SmallestInput | null }
/** What every test that was not rejected reaches together. */
export type Coverage = { tests: number; by_hand: number; line_pct: number | null; arm_pct: number | null; lines_hit: number[]; executable: number[]; arms_covered: string[] }
export type ChatReply = {
  answer: string; model: string | null; source: 'model' | 'facts'; problem: string | null
  citations: { text: string; start: number; end: number; paragraph: string | null; ok: boolean; problem: string | null }[]
}
/** CobolBot's answer: `links` are screens of this app, `chips` questions to offer next. */
export type BotReply = { answer: string; links: { label: string; to: string }[]; chips: string[]; source: 'model' | 'facts'; model: string | null; problem: string | null }
export type Range = [number, number]
export type TraceStep = { cobol_lines: Range; paragraph: string | null; code: string }
/** Which COBOL lines a piece of the translation, a test and a wrong value come from. Built by the parser and the runs. */
export type Trace = {
  module: string; program_id: string; source: string
  sections: { name: string; start: number; end: number }[]; paragraphs: { name: string; start: number; end: number }[]
  copies: { name: string; line: number; found: boolean }[]
  fields: { name: string; level: number; line: number; copybook: string | null; pic: string | null; groups: string[] }[]
  coverage: Pick<Coverage, 'tests' | 'by_hand' | 'line_pct' | 'arm_pct'>
  line_status: Record<string, 'covered' | 'uncovered' | 'partial'>
  /** Lines no input can reach, and why. */
  dead: { start: number; end: number; why: string }[]
  tests: { id: string; target_arm: string; decision: string; status: string; by_hand: boolean; lines_hit: number[]; arms_hit: string[] }[]
  translation: { translation: 'correct' | 'bug'; language: string; file: string; source: string
    mappings: { cobol_lines: Range; paragraph: string; python_lines: Range; covered_by_tests: string[] }[] } | null
  parity: { tests_run: number; tests_passed: number } | null
  failing: (Diff & { count: number; cobol_lines: Range | null; paragraph: string | null; python_lines: Range | null; steps: TraceStep[]; hint: string | null })[]
  note: string
}
export type FixSuggestion = {
  needed: boolean; message?: string; file?: string; cause?: string; cobol_lines?: number[]
  original?: string; replacement?: string; verified?: boolean; problem?: string
  before?: { passed: number; run: number }; after?: { passed: number; run: number } | null
  /** New inputs the accepted tests never used, run once every accepted test matches. */
  fresh?: { passed: number; run: number }
}
export type ReportRow = {
  source: 'sample_data' | 'baseline' | 'legacyguard'; line_pct: number | null; arm_pct: number | null
  wrong_expected: number | null; gemini_calls: number; tokens_in: number; tokens_out: number
  seconds: number | null; cost_usd: number; runs?: number; failed_runs?: number
}
export type ReportRun = {
  run_id?: string; source: string; run?: number; ok: boolean; error: string | null
  line_pct?: number | null; arm_pct?: number | null; rounds?: number; stop_reason?: string
  parity?: { tests: number; correct_passed: number; bug_caught: boolean }
}
export type TranslationSource = { file: string; source: string; code_edit: boolean; mutants: { id: number; line: number; change: string }[] }
export type TryResult = { line: number; change: string; tests_run: number; tests_passed: number; caught_by: string[]; diffs: Diff[]; timed_out?: boolean; note: string }
export type PortfolioProgram = ModuleInfo & {
  line_pct: number | null; arm_pct: number | null; tests: number; accepted: number; translation: boolean
  parity: { passed: number; run: number; bug_passed: number; bug_caught: boolean } | { error: string } | null
  mutation: { caught: number; mutants: number } | null; calls: string[]; transfers: string[]; copies: string[]
}
export type MutationScore = { module: string; mutants: number; of: number; caught: number; survivors: Planted[]; tests: number; note: string; only?: Record<string, Planted[]> }
export type Planted = { line: number; change: string; code?: string }
export type LostDigits = { module: string; watched: number; tests: number; lost: { line: number; code: string; fields: string[]; tests: string[] }[] }
export type SmallestInput = { test_id: string; records_before: number; records: number; runs: number; finished: boolean; inputs: Record<string, Record<string, string>[]>; diff: Diff; note: string
  /** Input files that were not there at all. */
  absent?: string[]
  /** The same input with one value changed a little, on which both programs agree. */
  near?: { file: string; record: number; field: string; differs: string; matches: string } | null }

export type Report = {
  rows: ReportRow[]; runs: ReportRun[]; assumptions: string[]
  available?: boolean; generated_at?: string; runs_per_source?: number
  jobs?: { job_id: string; status: string; stop_reason: string | null; line_pct: number; arm_pct: number; gemini_calls: number; tokens_in: number; tokens_out: number; seconds: number | null; error: string | null; created_at: string }[]
  mutation?: MutationScore | null
  cobol_mutation?: MutationScore | null
  lost_digits?: LostDigits | null
  run_log?: { run_id: string; test_id: string | null; source: string; rc: number | null; duration_ms: number | null; error: string | null; created_at: string }[]
}

// ---------- errors ----------
export class ApiError extends Error {
  code: ErrorCode
  constructor(code: ErrorCode, message: string) { super(message); this.code = code }
}

// ---------- transport ----------
async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  if (USE_FIXTURES) return fixture<T>(method, path, body)
  const init: RequestInit = { method }
  if (body instanceof FormData) init.body = body
  else if (body !== undefined) { init.body = JSON.stringify(body); init.headers = { 'Content-Type': 'application/json' } }
  let res: Response
  try {
    res = await fetch(API_BASE + path, init)
  } catch {
    throw new ApiError('network', `Cannot reach the LegacyGuard API at ${API_BASE}. Start it with "bash run_api.sh" in WSL.`)
  }
  const data = await res.json().catch(() => null)
  if (!res.ok) throw new ApiError((data?.error ?? 'network') as ErrorCode, data?.message ?? `HTTP ${res.status}`)
  return data as T
}

/** One program in any supported language: what it printed, the files it wrote and its exit code. */
export type AnyRun = { stdout: string; files: Record<string, string>; exit_code: number | null; error: string }
export type AnyTest = { why: string; stdin: string; files: Record<string, string>; expected: AnyRun; actual: AnyRun | null; difference: { where: string; line: number | null; field?: string; expected: string; actual: string } | null }
export type AnyLanguage = { id: string; name: string; ext: string; ready: boolean; reason: string }
export type TranslateOptions = { languages: AnyLanguage[]; examples: { id: string; name: string; language: string; about: string; source: string }[]; own_code: boolean; max_source: number }
export type TranslateJob = {
  job_id: string; status: 'running' | 'done' | 'failed'; source_language: string; target_language: string; source: string; own_translation: boolean; module: string | null
  log: string[]; rounds: { round: number; compiled: boolean; passed: number; run: number; new_inputs: { run: number; passed: number } | null }[]
  notes: string[]; error: string | null; seconds: number; note: string
  result: { code: string; round: number; build_error: string | null; tests: AnyTest[]; passed: number; new_inputs: { run: number; passed: number } | null; match: boolean
    /** What reading the new code showed, without running it. */
    remarks?: { line: number | null; rule: string; text: string }[] } | null
}
/** What an uploaded file is. check: how a conversion of it is tested, or null with the reason why it cannot be. */
export type Recognised = {
  language: string | null; module: string | null; match: 'same' | 'changed' | 'renamed' | null; changed_lines: number; program_id: string | null; kind: string | null
  job: string | null; reads: string[]; writes: string[]; check: 'records' | 'console' | null; reason: string; contract: string | null
}
export type TranslateBody = { example?: string; source?: string; source_language?: string; target_language: string; target_source?: string; tests?: { why: string; stdin: string }[] }

export const api = {
  translateOptions: () => call<TranslateOptions>('GET', '/api/translate'),
  translate: (body: TranslateBody) => call<{ job_id: string }>('POST', '/api/translate', body),
  recognise: (name: string, source: string, copybooks: Record<string, string>) => call<Recognised>('POST', '/api/translate/recognise', { name, source, copybooks }),
  translateJob: (id: string) => call<TranslateJob>('GET', `/api/translate/${id}`),
  translateZipUrl: (id: string) => `${API_BASE}/api/translate/${id}/download`,
  health: () => call<Health>('GET', '/api/health'),
  setReplay: (on: boolean) => call<Health>('POST', '/api/settings', { replay_mode: on }),
  modules: () => call<{ modules: ModuleInfo[] }>('GET', '/api/modules').then((r) => r.modules),
  loadSample: (id = moduleRef.id) => call<{ module_id: string }>('POST', '/api/modules', { sample: id }),
  /** The program (.cbl/.cob) plus any copybooks it needs, in one upload. */
  upload: (files: File[]) => {
    const fd = new FormData()
    const prog = files.find((f) => /\.(cbl|cob)$/i.test(f.name)) ?? files[0]
    fd.append('file', prog)
    files.filter((f) => f !== prog).forEach((f) => fd.append('copybooks', f))
    return call<{ module_id: string }>('POST', '/api/modules', fd)
  },
  source: () => call<{ module: string; source: string }>('GET', `/api/modules/${moduleRef.id}/source`),
  analyze: (refresh = false) => call<Analysis>('POST', `/api/modules/${moduleRef.id}/analyze${refresh ? '?refresh=true' : ''}`),
  generate: () => call<{ job_id: string }>('POST', `/api/modules/${moduleRef.id}/generate`),
  job: (id: string) => call<Job>('GET', `/api/jobs/${id}`),
  jobs: () => call<{ jobs: JobSummary[] }>('GET', `/api/modules/${moduleRef.id}/jobs`).then((r) => r.jobs),
  tests: () => call<TestCase[]>('GET', `/api/modules/${moduleRef.id}/tests`),
  decide: (id: string, decision: 'accept' | 'reject') => call<TestCase>('PATCH', `/api/tests/${id}`, { decision }),
  edit: (id: string, inputs: TestCase['inputs']) => call<TestCase>('PATCH', `/api/tests/${id}`, { inputs }),
  addTest: (inputs: TestCase['inputs'], target_arm: string, rationale: string) => call<TestCase>('POST', `/api/modules/${moduleRef.id}/tests`, { inputs, target_arm, rationale }),
  parity: (translation: 'correct' | 'bug', language = 'python') => call<ParityReport>('POST', `/api/modules/${moduleRef.id}/parity`, { translation, language }),
  languages: () => call<{ languages: Language[] }>('GET', `/api/modules/${moduleRef.id}/languages`).then((r) => r.languages),
  translation: () => call<TranslationSource>('GET', `/api/modules/${moduleRef.id}/translation`),
  tryChange: (body: { mutant: number } | { line: number; text: string }) => call<TryResult>('POST', `/api/modules/${moduleRef.id}/parity/try`, body),
  portfolio: () => call<{ programs: PortfolioProgram[]; note: string }>('GET', '/api/portfolio'),
  mutation: () => call<MutationScore>('POST', `/api/modules/${moduleRef.id}/mutation`),
  /** Bugs planted in the COBOL itself: up to 40 more per call, until a test is accepted, rejected or run again. */
  cobolMutation: () => call<MutationScore>('POST', `/api/modules/${moduleRef.id}/cobol-mutation`),
  lostDigits: () => call<LostDigits>('POST', `/api/modules/${moduleRef.id}/lost-digits`),
  smallest: (translation: 'correct' | 'bug', language = 'python') => call<SmallestInput>('POST', `/api/modules/${moduleRef.id}/parity/smallest`, { translation, language }),
  drift: () => call<Drift>('POST', `/api/modules/${moduleRef.id}/drift`),
  fresh: (translation: 'correct' | 'bug', language = 'python') => call<FreshResult>('POST', `/api/modules/${moduleRef.id}/parity/fresh`, { translation, language }),
  suggestFix: (translation: 'correct' | 'bug') => call<FixSuggestion>('POST', `/api/modules/${moduleRef.id}/parity/suggest-fix`, { translation }),
  chat: (body: { module: string; screen: string; question: string; translation: 'correct' | 'bug'; history: { role: string; text: string }[] }) => call<ChatReply>('POST', '/api/chat', body),
  cobolbot: (body: { question: string; history: { role: string; text: string }[] }) => call<BotReply>('POST', '/api/cobolbot', body),
  coverage: () => call<Coverage>('GET', `/api/modules/${moduleRef.id}/coverage`),
  trace: (translation: 'correct' | 'bug', language = 'python') => call<Trace>('GET', `/api/modules/${moduleRef.id}/trace?translation=${translation}&language=${language}`),
  report: () => call<Report>('GET', `/api/modules/${moduleRef.id}/report`),
  reportPdfUrl: () => `${API_BASE}/api/modules/${moduleRef.id}/report?format=pdf`,
  testPackUrl: () => `${API_BASE}/api/modules/${moduleRef.id}/test-pack`,
  portfolioPdfUrl: () => `${API_BASE}/api/portfolio?format=pdf`,
  reportHtmlUrl: () => `${API_BASE}/api/modules/${moduleRef.id}/report?format=html`,
}

// ---------- fixtures ----------
const fx = {
  health: structuredClone(healthFx) as Health,
  testsBy: {} as Record<string, TestCase[]>,
  modules: [
    { id: 'CBACT04C', name: 'CBACT04C', status: 'ready', reason: '' },
    { id: 'CBEXPORT', name: 'CBEXPORT', status: 'ready', reason: 'Compatibility patch, line numbers kept: the RECORD KEY is declared in WORKING-STORAGE.' },
    { id: 'CBSTM03B', name: 'CBSTM03B', status: 'subroutine', reason: 'Called by CBSTM03A; tested through it.' },
    { id: 'COBTUPDT', name: 'COBTUPDT', status: 'ready', reason: 'Runs on LegacyGuard\'s stand-in for DB2, not on a mainframe.' },
    { id: 'BADSYNTAX', name: 'BADSYNTAX', status: 'failed', reason: 'cobc could not compile badsyntax.cbl:\nbadsyntax.cbl:14: error: syntax error, unexpected END-IF' },
  ] as ModuleInfo[],
  jobPolls: 0,
}
const testsFor = () => (fx.testsBy[moduleRef.id] ??= structuredClone(testsFx) as unknown as TestCase[])
const delay = (ms: number) => new Promise((r) => setTimeout(r, ms))

async function fixture<T>(method: string, path: string, body?: any): Promise<T> {
  await delay(250)
  const p = path.split('?')[0]
  const out = (x: unknown) => structuredClone(x) as T
  if (p === '/api/health') return out(fx.health)
  if (p === '/api/settings') { fx.health.replay_mode = body.replay_mode; return out(fx.health) }
  if (p === '/api/modules' && method === 'GET') return out({ modules: fx.modules })
  if (p === '/api/modules') return out({ module_id: body?.sample ?? moduleRef.id, status: 'ready' })
  const owner = p.match(/^\/api\/modules\/([^/]+)\//)
  const info = owner && fx.modules.find((m) => m.id === owner[1])
  if (owner && !info) throw new ApiError('not_found', `Module ${owner[1]} is not loaded.`)
  if (info && info.status !== 'ready' && !p.endsWith('/source'))
    throw new ApiError(info.status === 'failed' ? 'compile_error' : 'invalid_input', `${info.id} cannot run here: ${info.reason}`)
  if (p.endsWith('/source')) return out({ module: moduleRef.id, source: sourceFx.replace(/\r\n/g, '\n') })
  if (p.endsWith('/analyze')) return out(analysisFx)
  if (p.endsWith('/generate')) { fx.jobPolls = 0; return out({ job_id: 'J0001' }) }
  if (p.endsWith('/jobs')) return out({ jobs: fx.jobPolls ? [{ job_id: 'J0001', status: 'done', stop_reason: (jobFx as unknown as Job).stop_reason, line_pct: 0, arm_pct: 0, created_at: '' }] : [] })
  if (p.startsWith('/api/jobs/')) {
    // Replay the fixture job over a few polls so the meter and feed animate.
    const full = jobFx as unknown as Job
    const step = Math.min(++fx.jobPolls, full.log.length)
    const done = step >= full.log.length
    const frac = step / full.log.length
    const hit = full.lines_hit ?? []
    return out({ ...full, status: done ? 'done' : 'running', stop_reason: done ? full.stop_reason : null,
      log: full.log.slice(0, step), round: step < 6 ? 1 : 2, line_pct: +(full.line_pct * frac).toFixed(1),
      arm_pct: +((full.arm_pct ?? 0) * frac).toFixed(1), lines_hit: hit.slice(0, Math.round(hit.length * frac)) })
  }
  if (p.endsWith('/tests') && method === 'POST') {
    // Fixture mode cannot run GnuCOBOL: the new test is stored but has no run.
    const t: TestCase = { id: `T${String(testsFor().length + 1).padStart(3, '0')}`, module: moduleRef.id, round: 0, target_arm: body.target_arm,
      rationale: body.rationale || 'Written by an engineer', inputs: body.inputs, status: 'unverified', decision: 'pending',
      provenance: { model: null, source: 'engineer', created_at: new Date().toISOString().slice(0, 19) }, edits: 0, run: null }
    testsFor().push(t); return out(t)
  }
  if (p.endsWith('/tests')) return out(testsFor())
  if (p.startsWith('/api/tests/')) {
    const t = testsFor().find((x) => x.id === p.split('/').pop())
    if (!t) throw new ApiError('not_found', 'No such test.')
    if (body.inputs) { t.inputs = body.inputs; t.edits = (t.edits ?? 0) + 1; t.decision = 'pending'; t.run = null; t.status = 'unverified' }
    else t.decision = body.decision === 'accept' ? 'accepted' : 'rejected'
    return out(t)
  }
  if (p.endsWith('/suggest-fix')) return out({
    needed: true, file: 'translations/cbact04c_bug.py', cause: 'The Python rounds the interest to 2 places. The COBOL COMPUTE has no ROUNDED, so it truncates.',
    cobol_lines: [467], original: 'Decimal(str(round(float(balance * rate) / 1200, 2)))',
    replacement: '((balance * rate) / 1200).quantize(Decimal("0.01"), rounding=ROUND_DOWN)',
    verified: true, before: { passed: 0, run: 1 }, after: { passed: 1, run: 1 }, fresh: { passed: 40, run: 40 } })
  if (p.endsWith('/languages')) return out({ languages: [] })
  if (p.endsWith('/parity')) {
    if (!testsFor().some((t) => t.decision === 'accepted')) throw new ApiError('invalid_input', 'No accepted tests yet. Accept tests on the Review screen first.')
    return out(body.translation === 'bug' ? parityBugFx : parityOkFx)
  }
  if (p.endsWith('/report')) return out(reportFx)
  if (p === '/api/cobolbot') return out({ answer: 'Sample data, no model asked. Open **All programs** to see the 44 programs.', links: [{ label: 'All programs', to: '/portfolio' }],
    chips: ['How do I test a program?', 'What can LegacyGuard not do?'], source: 'facts', model: null, problem: 'The app runs on saved sample data.' })
  if (p === '/api/chat') {
    const x = analysisFx.paragraphs[0], text = `[Lines ${x.start}-${x.end}, ${x.name}]`
    return out({ answer: `Sample data, no model asked. The program starts with ${text}.`, model: null, source: 'facts', problem: 'The app runs on saved sample data.',
      citations: [{ text, start: x.start, end: x.end, paragraph: x.name, ok: true, problem: null }] })
  }
  if (p.endsWith('/trace')) return out({ module: moduleRef.id, program_id: moduleRef.id, source: sourceFx.replace(/\r\n/g, '\n'), sections: [], copies: [], fields: [], dead: [], tests: [], failing: [],
    paragraphs: analysisFx.paragraphs.map(({ name, start, end }) => ({ name, start, end })), coverage: { tests: 0, by_hand: 0, line_pct: null, arm_pct: null }, line_status: {},
    translation: null, parity: null, note: 'Sample data. Evidence within the tested inputs.' })
  if (p.endsWith('/coverage')) {
    const ran = testsFor().filter((t) => t.run && t.decision !== 'rejected'), full = jobFx as unknown as Job
    return out({ tests: ran.length, by_hand: 0, line_pct: ran.length ? full.line_pct : null, arm_pct: ran.length ? full.arm_pct : null,
      lines_hit: full.lines_hit ?? [], executable: full.executable ?? [], arms_covered: full.arms_covered ?? [] })
  }
  throw new ApiError('not_found', `No fixture for ${method} ${path}`)
}
