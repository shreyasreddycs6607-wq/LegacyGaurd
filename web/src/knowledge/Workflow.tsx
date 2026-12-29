import { useRef, useState } from 'react'
import { Chip, Panel } from '../ui'
import { answer, flow, parts, plain, question, summary, words, type Step } from './plain'
import type { Node, Ref, State } from './types'

const partName = (n: Node) => `${n.program_id ?? n.source_refs[0].file_id} · ${n.kind === 'paragraph' ? words(n.name) : 'main'}`

/** The lines of a step with two lines before and after, opened where it was clicked. */
function Evidence({ s, file, step }: { s: State; file: string; step: Step }) {
  const lines = (s.files[file] ?? '').split('\n')
  const from = Math.max(1, step.line - 2)
  const books = new Set(s.static_analysis.nodes.filter((n) => n.kind === 'copybook').map((n) => n.source_refs[0].file_id))
  const fields = s.static_analysis.nodes.filter(
    (n) => n.kind === 'variable' && (n.source_refs[0].file_id === file || books.has(n.source_refs[0].file_id)) && n.pic && new RegExp(`(^|[^A-Z0-9-])${n.name}([^A-Z0-9-]|$)`, 'i').test(step.code),
  )
  return (
    <div className="mt-2 border border-line rounded bg-surface text-sm">
      <p className="px-3 py-2 border-b border-line text-muted">
        The COBOL behind this step, from {file}. The marked lines are the step itself.
      </p>
      <div className="py-2 font-mono text-[13px] overflow-x-auto">
        {lines.slice(from - 1, step.end + 2).map((l, i) => {
          const on = from + i >= step.line && from + i <= step.end
          return (
            <div key={i} className={`px-3 whitespace-pre ${on ? 'bg-tint text-ink' : 'text-muted'}`}>
              {String(from + i).padStart(4)}  {l}
            </div>
          )
        })}
      </div>
      {fields.map((f) => (
        <p key={f.id} className="px-3 py-1.5 border-t border-line text-muted">
          <code className="text-ink">{f.name}</code> is a field declared as <code className="text-ink">PIC {f.pic}</code>
          {/^X$/i.test(f.pic!) ? ', which holds one character' : ''}.
        </p>
      ))}
    </div>
  )
}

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
  const processes = parts(s)
  const [trail, setTrail] = useState<string[]>([])
  const [open, setOpen] = useState('')
  const top = useRef<HTMLDivElement>(null)
  const owner = processes.find((n) => n.id === trail.at(-1)) ?? processes[0]
  const back = processes.find((n) => n.id === trail.at(-2)) ?? processes[0]
  const steps = owner ? flow(s, owner) : []
  const groups = nodes.filter((n) => n.kind === 'variable' && n.data_type === 'group')
  const go = (to: string[]) => {
    setTrail(to)
    setOpen('')
    top.current?.scrollIntoView({ block: 'start' })
  }

  const show = (list: Step[], number = '') => (
    <ol className="space-y-2">
      {list.map((x, i) => {
        const no = number + (i + 1)
        const verb = parents.get(x.rule?.node_id ?? '')?.verb
        const text = x.arms.length && x.rule ? question(x.rule, verb) : plain(x.code)
        const target = processes.find((p) => p.id === x.opens)
        return (
          <li key={x.id} className={`border rounded ${x.arms.length ? 'border-tint-border' : 'border-line'} bg-surface p-3`}>
            <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
              <span className="text-muted text-sm tabular-nums">{no}</span>
              <button aria-expanded={open === x.id} className="flex-1 basis-64 min-w-0 text-left" onClick={() => setOpen(open === x.id ? '' : x.id)}>
                <strong className="block">{text}</strong>
                <code className="block text-[13px] text-muted break-words">
                  line {x.line}: {x.code}
                </code>
              </button>
              {x.rule && (
                <button className="text-sm text-accent font-semibold" onClick={() => review(x.rule!.rule_id)}>
                  Review rule {x.rule.rule_id}
                </button>
              )}
              {target && (
                <button className="text-sm text-accent font-semibold" onClick={() => go([...(trail.length ? trail : [owner.id]), target.id])}>
                  Open {target.program_id !== owner.program_id ? target.program_id : words(target.name)}
                </button>
              )}
              <button className="text-sm text-accent" onClick={() => setOpen(open === x.id ? '' : x.id)}>
                {open === x.id ? 'Hide code' : 'Show code'}
              </button>
            </div>
            {open === x.id && <Evidence s={s} file={owner.source_refs[0].file_id} step={x} />}
            {x.arms.length > 0 && (
              <div className="mt-3 space-y-3">
                {x.arms.map((a, j) => (
                  <div key={j} className="border-l-2 border-accent pl-3">
                    <p className="mb-1.5">
                      <Chip tone="accent">{answer(a.label, verb)}</Chip>
                    </p>
                    {a.steps.length ? show(a.steps, `${no}.${j + 1}.`) : <p className="text-sm text-muted">Nothing extra happens. It goes on with the next step.</p>}
                  </div>
                ))}
              </div>
            )}
          </li>
        )
      })}
    </ol>
  )

  return (
    <>
      {owner && (
        <div ref={top}>
        <Panel
          title="Process flow"
          actions={
            <select aria-label="Program and part" value={owner.id} onChange={(e) => go([e.target.value])}>
              {processes.map((n) => (
                <option key={n.id} value={n.id}>
                  {partName(n)}
                </option>
              ))}
            </select>
          }
        >
          <div className="p-4 space-y-3">
            <p className="text-sm text-muted">
              What the program does, from top to bottom. The words come from fixed patterns, not from AI. Click a step to see its COBOL.
              A few statements, such as STRING, are not listed as steps.
            </p>
            <p>
              <strong>{partName(owner)}.</strong> {summary(steps)}
            </p>
            {trail.length > 1 && (
              <button className="text-accent font-semibold" onClick={() => go(trail.slice(0, -1))}>
                Back to {partName(back)}
              </button>
            )}
            {show(steps)}
          </div>
        </Panel>
        </div>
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
