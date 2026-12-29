import { STAGES, STATE_WORDS, type StageState } from './stages'

const FILL: Record<StageState, string> = { todo: 'bg-line', running: 'bg-accent going', waiting: 'bg-warn', failed: 'bg-fail', stale: 'bg-warn-border', started: 'bg-tint-border', done: 'bg-pass' }

/** The five stages of a project as five bars, for lists. The words beside it say the same, so nothing depends on the colour. */
export default function Track({ states }: { states: StageState[] }) {
  const done = states.filter((s) => s === 'done').length
  const at = states.findIndex((s) => s !== 'done' && s !== 'todo')
  return (
    <div className="min-w-40">
      <div className="flex gap-1" aria-hidden="true">{states.map((s, i) => <span key={STAGES[i].id} title={`${STAGES[i].title}: ${STATE_WORDS[s]}`} className={`h-1.5 flex-1 rounded-sm ${FILL[s]}`} />)}</div>
      <p className="text-xs text-muted mt-1">{done === 5 ? 'All five stages done' : at >= 0 ? `${STAGES[at].title}: ${STATE_WORDS[states[at]].toLowerCase()}` : `${done} of 5 stages done`}</p>
    </div>
  )
}
