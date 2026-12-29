// Typed client for the modernization pipeline (shapes: docs/pipeline-contracts.md).
import { API_BASE, call } from '../../api'

export type StageStatus = 'pending' | 'running' | 'completed' | 'failed' | 'blocked' | 'requires_review' | 'skipped' | 'stale'
export type ComparisonStatus = 'passed' | 'failed' | 'compilation_error' | 'runtime_error' | 'timed_out' | 'unsupported' | 'blocked' | 'inconclusive'
export type ReviewStatus = 'pending' | 'approved' | 'rejected' | 'needs_clarification'
export type Metrics = {
  total: number; executed: number; comparable: number; passed: number; failed: number; execution_errors: number; unsupported: number; blocked: number; inconclusive: number
  rules: number; rules_tested: number; untested_rules: string[]; parity_pct: number | null; execution_pct: number | null; rule_pct: number | null; all_match: boolean
}
export type Runtimes = { cobol: Tool; python: Tool; isolation: { level?: string; safe: boolean; text: string }; note: string }
type Tool = { ready: boolean; version: string | null; reason: string }
export type ProjectRow = { project_id: string; name: string; kind: string; example: string | null; created_at: string; source_revision: string; status: string | null; current_stage: string | null; metrics: Metrics | null; updated_at: string; approved: boolean; knowledge_project?: string | null; /** Something was decided or changed since the run stopped. */ moved?: boolean }
export type Sample = { domain: string; project_id: string; title: string; company: string; notice: string; programs: string[] }
export type ProjectList = { projects: ProjectRow[]; runtimes: Runtimes; own_code: boolean; programs: string[]; knowledge: { connected: boolean; reason: string } }
export type Decision = { decision: 'approved' | 'rejected' | 'changes_requested'; actor: string; comment: string; created_at: string; valid: boolean; changed: string[]; version: number }
export type Project = {
  project_id: string; name: string; kind: 'console' | 'records' | 'unsupported'; module: string | null; example: string | null; source_revision: string; busy: boolean
  files: { file_id: string; file_name: string; content: string }[]
  analysis: { program_id: string; lines: number; paragraphs: { name: string; start: number; end: number }[]; branches: { id: string; line: number; condition: string; arms: { id: string; start: number | null; end: number | null; dead?: string }[] }[]
    files: { key: string; fd: string; org: string; mode: string }[]; fields: { name: string; level: number; line: number; pic: string | null; copybook: string | null }[]; dependencies: { kind: string; name: string }[]; unresolved: string[]; unsupported: string[]; warnings: string[] }
  conversion: { version: number; origin: string; label: string; stale: string[] } | null
  suite: { version: number; tests: number; stale: string[] } | null
  parity: { version: number; metrics: Metrics; stale: string[] } | null
  approval: Decision | null; revisions: { source_revision: string; created_at: string; reason: string }[]
}
export type StageRow = { id: string; title: string; by: string; status: StageStatus; detail: string; started_at: string | null; finished_at: string | null }
export type Pipeline = { pipeline_run_id: string | null; status: string; current_stage: string | null; stages: StageRow[]; log: string[]; history: { pipeline_run_id: string; status: string; created_at: string }[] }
export type Rule = {
  rule_id: string; version: number; title: string; description: string; condition: string; action: string; else_action: string; inputs: string[]; outputs: string[]
  source_refs: { file_name: string; start_line: number; end_line: number }[]; evidence_status: string; review_status: ReviewStatus; reviewer_id: string | null; reviewed_at: string | null
}
export type Rules = { rules: Rule[]; origin: string; warnings: string[]; editable: boolean; knowledge_project: string | null }
export type Conversion = {
  version: number; origin: 'generated' | 'regenerated' | 'engineer' | 'reference' | 'planted_bug'; state: 'accepted' | 'proposed' | 'rejected'; label: string; notes: string[]; warnings: string[]; instructions: string
  parent_version: number | null; source_revision: string; created_at: string; generated_files: { file_name: string; content: string }[]; rule_mappings: { rule_id: string; start_line: number; end_line: number }[]
}
export type Test = {
  test_id: string; title: string; category: string; business_rule_ids: string[]; stdin: string; input_files: { name: string; content: string }[]
  expected_output: string | null; created_by: string; review_status: ReviewStatus
}
export type Tests = { suite_version: number | null; tests: Test[]; stale: string[]; versions: { version: number; why: string; created_at: string; tests: number }[] }
export type Diff = { where: string; line: number | null; field: string | null; expected: string; actual: string }
export type Side = { status: string; stdout: string; stderr: string; exit_code: number | null }
export type Compared = Omit<Test, 'created_by' | 'review_status' | 'expected_output'> & {
  comparison_status: ComparisonStatus; differences: Diff[]; cobol_execution: Side; python_execution: Side; files: { cobol: Record<string, string>; python: Record<string, string> }
  lines_hit: number[]; engineer_expected: { text: string; original_agrees: boolean } | null
}
export type Parity = { version: number; metrics: Metrics; tests: Compared[]; stale: string[]; note: string; basis: { conversion: number; suite: number }; policy: { name: string; options: string[] }; errors: { runtime: string; status: string; text: string }[] }
export type ParityResults = {
  result: Parity | null; policies: Record<string, string>; normalize: string[]
  history: { version: number; created_at: string; conversion: number; suite: number; policy: string; metrics: Metrics }[]
  regression: { run: number; passed: number; added: number; basis: { conversion: number } } | null
}
export type Failure = {
  test_id: string; title: string; status: ComparisonStatus; category: string; observed: Diff[]; error: string; expected_from: string; suspected_cause: string; suggested_correction: string; verification: string
  cobol_evidence: { line: number; code: string; paragraph: string | null }[]; python_evidence: { line: number; code: string }[]; rules: { rule_id: string; title: string; condition: string; review_status: ReviewStatus }[]
  earlier_fixes: { category: string; correction: string }[]; model_cause?: string; model_correction?: string; model?: string
}
export type Diagnosis = { conversion_version: number; stale: string[]; failures: Failure[]; fixes: { artifact_id: string; category: string; correction: string; rule_ids: string[]; approved_by: string | null; conversion_versions: number[] }[] }
export type Anomalies = { available: boolean; method: string; observations: Record<string, number>; flagged: { test_id: string; runtime: string; factor: number; why: string }[]; notes: string[]; note: string }
export type TraceRow = {
  source_file: string; source_lines: string; start: number; rule_id: string | null; rule_version: number | null; rule_title: string; review_status: string; reviewer: string | null; target_lines: string | null; mapping: string
  outcomes_tested: string; tests: string[]; result: string; tone: 'none' | 'pass' | 'fail'; approval: string
}
export type Matrix = { rows: TraceRow[]; stale: string[]; origin: string; unmapped_code: { name: string; start: number; end: number }[]; summary: { rules: number; untested: string[]; unapproved: string[]; without_code: string[]; conditions_without_rule: number; mapped_pct: number | null } }
export type Readiness = { conversion_version: number | null; metrics: Metrics | null; rules: { approved: number; pending: number; rejected: number }; blocking: string[]; open: string[]; limits: string[]; decision: Decision | null; history: Decision[] }
export type Documents = { document: { version: number; created_at: string; files: Record<string, string>; stale: string[] } | null; versions: { version: number; created_at: string; stale: string[] }[] }
export type Execution = { runtime: 'cobol' | 'python'; version: number; created_at: string; status: string; error: string; diagnostics: { line?: number; text?: string; message?: string }[]; source_revision: string; conversion_version: number | null; test_suite_version: number; tests: number }
export type System = {
  storage: { database_bytes: number; disk_free_bytes: number; projects: number; artifacts: number; events: number; tests: number }
  security: { own_code: boolean; code_edit: boolean; debug: boolean; sign_in: boolean; isolation: { level: string; safe: boolean; text: string } }
  limits: { source_characters: number; upload_bytes: number; copybooks: number }; domain_model: boolean
}
export type AuditEvent = { event_id: string; event_type: string; actor_id: string; artifact_type: string; artifact_id: string; artifact_version: number | null; timestamp: string; metadata: Record<string, unknown> }

const at = (id: string, path = '') => `/api/projects/${encodeURIComponent(id)}${path}`
export const get = <T,>(id: string, path = '') => call<T>('GET', at(id, path))
export const post = <T,>(id: string, path: string, body: object = {}) => call<T>('POST', at(id, path), body)
export const listProjects = () => call<ProjectList>('GET', '/api/projects')
export const listSamples = () => call<Sample[]>('GET', '/api/samples')
export const getSystem = () => call<System>('GET', '/api/system')
export const createProject = (body: object) => call<Project>('POST', '/api/projects', body)
export const fileUrl = (id: string, path: string) => API_BASE + at(id, path)
