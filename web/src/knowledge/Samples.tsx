import { useEffect, useState } from 'react'
import { call } from '../api'
import { Button, ErrorPanel, Panel } from '../ui'

type Score = { expected: number; found: number; extracted: number; supported: number; conflicts: { planted: number; found: number; false_alarms: number } }
export type Sample = {
  domain: string
  project_id: string
  title: string
  company: string
  notice: string
  counts: { programs: number; copybooks: number; documents: number; tests: number }
  programs: string[]
  score: Score | null
}

/** The three made-up companies. Loading one runs the same analysis as an upload. */
export default function Samples({ open }: { open: (s: Sample) => void }) {
  const [list, setList] = useState<Sample[]>()
  const [err, setErr] = useState<unknown>(null)
  useEffect(() => {
    let stop = false
    call<Sample[]>('GET', '/api/samples').then(
      (l) => !stop && setList(l),
      (e) => !stop && setErr(e),
    )
    return () => {
      stop = true
    }
  }, [])
  if (err) return <ErrorPanel error={err} />
  if (!list) return <progress className="w-full" aria-label="Loading the sample companies" />
  return (
    <Panel title="Sample companies">
      <div className="grid lg:grid-cols-3">
        {list.map((s) => (
          <div key={s.domain} className="p-4 space-y-2 border-b lg:border-b-0 lg:border-r border-line last:border-0">
            <h2 className="text-lg font-bold">{s.title}</h2>
            <p className="text-sm text-muted">{s.company}</p>
            <p className="text-sm">
              {s.counts.programs} programs, {s.counts.copybooks} copybooks, {s.counts.documents} policy documents,{' '}
              {s.counts.tests} test cases
            </p>
            {s.score && (
              <p className="text-sm">
                Rule extraction, last measured: {s.score.found} of {s.score.expected} expected rules found.{' '}
                {s.score.supported} of {s.score.extracted} extracted rules are in the answer key.
              </p>
            )}
            <Button onClick={() => open(s)}>Load {s.domain}</Button>
          </div>
        ))}
      </div>
      <p className="px-4 py-3 text-sm text-muted border-t border-line">{list[0]?.notice}</p>
    </Panel>
  )
}
