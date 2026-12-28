export type Ref = { file_id: string; start_line: number; end_line: number }
export type Node = {
  id: string
  name: string
  kind: string
  source_refs: Ref[]
  parent?: string
  missing?: boolean
  pic?: string
  value?: string
  data_type?: string
  verb?: string
}
export type Edge = { source: string; target: string; relation: string; inferred: boolean }
export type Rule = {
  rule_id: string
  version: number
  title: string
  description: string
  business_process: string
  condition: string
  action: string
  else_action: string
  inputs: string[]
  outputs: string[]
  dependencies: string[]
  evidence_status: string
  review_priority: string
  review_status: string
  reasons: string[]
  guards?: { condition: string; arm: string }[]
  source_refs: Ref[]
  arms?: { label: string; action: string }[]
  tests: { test_id: string; comparison_status: string; differences: unknown[] }[]
  mappings: { target_file: string; start_line: number; end_line: number }[]
  notes?: { kind: string; text: string; actor: string }[]
  node_id?: string
}
export type Doc = {
  id: string
  version: number
  document_type: string
  content: string
  approval_status: string
  source_refs: Ref[]
  external?: boolean
}
export type State = {
  project_id: string
  source_revision: string
  files: Record<string, string>
  rules: Rule[]
  documents: Doc[]
  integration: string
  audit: string
  notice?: string
  domain: { label: string; method: string; model_version: string; warning?: string }
  failed_tests: string[]
  risk_assessment: {
    modules?: Record<string, { score: number; level: string }>
    level: string
    score: number
    method: string
    explanation: string
    factors: Record<string, number>
  }
  static_analysis: {
    nodes: Node[]
    dependencies: Edge[]
    metrics: Record<string, number>
    cycle: string[]
    unsupported_constructs: string[]
    unresolved_dependencies: { name: string; source_refs: Ref[] }[]
  }
}
export type Result = {
  answer?: string
  warnings: string[]
  results: {
    chunk_id: string
    content: string
    document_type: string
    rank: number
    rule_id?: string
    approval_status?: string
    source_refs: Ref[]
    cosine: number
    bm25: number
  }[]
}
