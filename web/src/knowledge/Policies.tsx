import { useState } from 'react'
import { Button, buttonClass, Chip, Empty, Panel } from '../ui'
import type { PolicyCheck, Ref, State } from './types'

const STATUS: Record<PolicyCheck['status'], [string, 'pass' | 'fail' | 'warn' | 'neutral']> = {
  MATCHED: ['Same', 'pass'],
  POLICY_CONFLICT: ['Code and policy differ', 'fail'],
  PROPOSED_POLICY_CHANGE: ['Proposed change', 'warn'],
  INSUFFICIENT_EVIDENCE: ['Not found in the code', 'neutral'],
}
export const DECISIONS = {
  preserve: 'Keep what the program does',
  change: 'Record an intended change',
  clarify: 'Ask the business',
} as const

/** What the COBOL does next to what the policies say. A difference waits for a person; the program never changes here. */
export default function Policies(p: {
  s: State
  sample: boolean
  loadRevisions: () => void
  add: (file: File) => void
  decide: (check: PolicyCheck, decision: string, reason: string) => void
  review: (rule: string) => void
  inspect: (ref: Ref) => void
}) {
  const checks = p.s.policy_checks ?? []
  const differ = checks.filter((c) => c.status === 'POLICY_CONFLICT' || c.status === 'PROPOSED_POLICY_CHANGE')
  const rest = checks.filter((c) => !differ.includes(c))
  const policies = p.s.documents.filter((d) => d.policy)
  return (
    <div className="space-y-4">
      <Panel
        title="Policies"
        actions={
          p.sample && !policies.some((d) => d.policy?.status === 'proposed') ? (
            <Button onClick={p.loadRevisions}>Load the proposed policies</Button>
          ) : undefined
        }
      >
        <div className="p-4 space-y-3 text-sm">
          {policies.length ? (
            <p>
              {policies.length} documents, {checks.length} limits compared, {differ.length} different.
            </p>
          ) : (
            <p>No policies yet. Add one to compare it with the code.</p>
          )}
          <label>
            Add a policy (Markdown with a table: Limit, Value, Name in the program)
            <input
              type="file"
              accept=".md,.txt"
              onChange={(e) => {
                if (e.target.files?.[0]) p.add(e.target.files[0])
                e.target.value = ''
              }}
            />
          </label>
        </div>
      </Panel>
      {differ.map((c) => (
        <Difference key={c.check_id + c.policy_value + c.code_value} c={c} {...p} />
      ))}
      <Panel title="Limits that agree, or have no match">
        {rest.length ? (
          <div className="overflow-x-auto">
            <table>
              <thead>
                <tr>
                  <th>Limit</th>
                  <th>In the code</th>
                  <th>In the policy</th>
                  <th>Document</th>
                  <th>Result</th>
                </tr>
              </thead>
              <tbody>
                {rest.map((c) => (
                  <tr key={c.check_id}>
                    <td>
                      {c.label}
                      <span className="block font-mono text-muted">{c.name}</span>
                    </td>
                    <td className="tnum">{c.code_value ?? 'None'}</td>
                    <td className="tnum">{c.policy_value}</td>
                    <td>
                      {c.document}, version {c.policy_version}
                    </td>
                    <td>
                      <Chip tone={STATUS[c.status][1]}>{STATUS[c.status][0]}</Chip>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <Empty>Nothing compared yet.</Empty>
        )}
      </Panel>
      {!!policies.length && !!p.s.undocumented_limits?.length && (
        <Panel title="Limits in the code that no policy mentions">
          <ul className="p-4 text-sm space-y-1">
            {p.s.undocumented_limits.map((l) => (
              <li key={l.name}>
                <span className="font-mono">{l.name}</span> is {l.value} ({l.file_name}, line {l.line})
              </li>
            ))}
          </ul>
        </Panel>
      )}
    </div>
  )
}

function Difference({
  c,
  decide,
  review,
  inspect,
}: {
  c: PolicyCheck
  decide: (check: PolicyCheck, decision: string, reason: string) => void
  review: (rule: string) => void
  inspect: (ref: Ref) => void
}) {
  const [choice, setChoice] = useState('preserve')
  const [reason, setReason] = useState('')
  return (
    <Panel title={c.label} actions={<Chip tone={STATUS[c.status][1]}>{STATUS[c.status][0]}</Chip>}>
      <div className="p-4 grid lg:grid-cols-3 gap-4 text-sm">
        <div>
          <p className="text-muted">The program uses</p>
          <p className="text-2xl font-bold tnum">{c.code_value}</p>
          <p className="font-mono">{c.name}</p>
          {c.code_ref && (
            <button className="text-accent" onClick={() => inspect(c.code_ref!)}>
              {c.code_ref.file_id}, line {c.code_ref.start_line}
            </button>
          )}
        </div>
        <div>
          <p className="text-muted">The policy says</p>
          <p className="text-2xl font-bold tnum">{c.policy_value}</p>
          <p>
            {c.document}, version {c.policy_version}
          </p>
          <p>
            {c.policy_status}, from {c.effective_date || 'no date given'}
          </p>
        </div>
        <div>
          <p className="text-muted">Rules that use it</p>
          <div className="flex flex-wrap gap-2">
            {c.rule_ids.map((r) => (
              <button key={r} className="text-accent font-mono" onClick={() => review(r)}>
                {r}
              </button>
            ))}
          </div>
        </div>
      </div>
      <div className="px-4 pb-4 text-sm">
        {c.decision ? (
          <p>
            <strong>{DECISIONS[c.decision.decision]}.</strong> {c.decision.reviewer_id}: {c.decision.reason}
          </p>
        ) : (
          <form
            className="flex flex-wrap gap-3 items-end"
            onSubmit={(e) => {
              e.preventDefault()
              decide(c, choice, reason)
            }}
          >
            <label>
              Decision
              <select value={choice} onChange={(e) => setChoice(e.target.value)}>
                {Object.entries(DECISIONS).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex-1 min-w-48">
              Reason
              <input className="w-full" required value={reason} onChange={(e) => setReason(e.target.value)} />
            </label>
            <button className={buttonClass()}>Save decision</button>
          </form>
        )}
        <p className="text-muted mt-2">The program and its conversion stay as they are. This records what was decided.</p>
      </div>
    </Panel>
  )
}
