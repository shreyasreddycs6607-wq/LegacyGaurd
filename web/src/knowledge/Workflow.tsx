import { useState } from 'react'
import { Chip, Panel } from '../ui'
import type { Ref, State } from './types'

export default function Workflow({
  s,
  inspect,
  review,
}: {
  s: State
  inspect: (ref: Ref) => void
  review: (id: string) => void
}) {
  const { nodes, dependencies } = s.static_analysis
  const parents = new Map(nodes.map((n) => [n.id, n]))
  const processes = nodes.filter((n) => nodes.some((m) => m.parent === n.id && m.kind === 'statement'))
  const [selected, setSelected] = useState('')
  const owner = processes.find((n) => n.id === selected) ?? processes[0]
  const steps = nodes.filter((n) => n.parent === owner?.id && n.kind === 'statement')
  const decisions = s.rules.filter((r) => r.node_id && parents.get(r.node_id)?.parent === owner?.id)
  const groups = nodes.filter((n) => n.kind === 'variable' && n.data_type === 'group')
  return (
    <>
      {owner && (
        <Panel
          title="Process flow"
          actions={
            <select aria-label="Process" value={owner.id} onChange={(e) => setSelected(e.target.value)}>
              {processes.map((n) => (
                <option key={n.id} value={n.id}>
                  {n.source_refs[0].file_id} · {n.name}
                </option>
              ))}
            </select>
          }
        >
          <p className="text-sm text-muted p-3">
            Source order within this process. Choose a decision to review its evidence.
          </p>
          <div className="flex items-center gap-2 overflow-auto p-4 bg-page">
            {steps.map((n) => {
              const ref = n.source_refs[0]
              const rule = decisions.find(
                (r) => r.source_refs[0].start_line === ref.start_line && parents.get(r.node_id!)?.verb === n.verb,
              )
              if (
                decisions.some(
                  (r) =>
                    r.condition &&
                    r.source_refs[0].start_line < ref.start_line &&
                    r.source_refs[0].end_line >= ref.start_line,
                )
              )
                return null
              return (
                <div key={n.id} className="flex gap-3 items-center shrink-0">
                  <button
                    className="max-w-52 rounded border border-rule bg-surface p-3 text-left text-sm"
                    onClick={() => (rule ? review(rule.rule_id) : inspect(ref))}
                  >
                    <span className="block text-xs text-muted">
                      L{ref.start_line} · {n.verb}
                    </span>
                    <strong>{rule?.condition || n.name}</strong>
                    {rule && (
                      <div>
                        <Chip tone="accent">
                          {rule.rule_id} · {rule.review_status}
                        </Chip>
                      </div>
                    )}
                  </button>
                  {rule?.arms?.length ? (
                    <div className="grid gap-2">
                      {rule.arms.map((arm, j) => (
                        <button
                          key={j}
                          className="bg-surface border-l-2 border-accent p-2 text-sm max-w-72 text-left"
                          onClick={() => inspect(ref)}
                        >
                          <strong>↳ {arm.label}</strong>
                          <pre>{arm.action || 'Continue'}</pre>
                        </button>
                      ))}
                    </div>
                  ) : null}
                  {n.verb !== 'STOP' && n.verb !== 'GOBACK' && <span>→</span>}
                </div>
              )
            })}
          </div>
        </Panel>
      )}
      {groups.length > 0 && (
        <Panel title="Record relationships">
          <div className="p-4 max-h-64 overflow-auto space-y-3">
            {groups.map((g) => (
              <div key={g.id} className="flex gap-2 flex-wrap items-center">
                <button className="font-bold text-accent" onClick={() => inspect(g.source_refs[0])}>
                  {g.name}
                </button>{' '}
                →
                {dependencies
                  .filter((e) => e.target === g.id && e.relation === 'DEPENDS_ON')
                  .map((e) => {
                    const child = parents.get(e.source)!
                    return (
                      <button
                        key={e.source}
                        className="border border-line p-1 text-sm"
                        onClick={() => inspect(child.source_refs[0])}
                      >
                        {child.name}
                      </button>
                    )
                  })}
              </div>
            ))}
          </div>
        </Panel>
      )}
    </>
  )
}
