// The knowledge record of a pipeline project, for the stages that show it.
import { useState, type ReactNode } from 'react'
import { ApiError, call } from '../api'
import { get, type Rules } from '../screens/modernize/client'
import { Code, useLoad } from '../screens/modernize/parts'
import { Button, Empty, ErrorPanel, Panel, SkeletonRows } from '../ui'
import type { Ref, State } from './types'

const url = (id: string) => `/api/projects/${encodeURIComponent(id)}/analysis`
/** What is stored under this name, or nothing when it was not analysed yet. */
export async function readState(id: string): Promise<State | null> {
  try { return await call<State>('GET', url(id)) } catch (e) { if (e instanceof ApiError && e.code === 'not_found') return null; throw e }
}
/** The record that belongs to a project. `old` says that it was made from an earlier source. */
export async function projectState(id: string, source: string): Promise<{ state: State | null; old: boolean }> {
  const { knowledge_project } = await get<Rules>(id, '/rules')
  const state = knowledge_project ? await readState(knowledge_project) : null
  return { state, old: !!state && !Object.values(state.files).some((f) => f.trimEnd() === source.trimEnd()) }
}

/** Loads the record and hands it on, or says what to do to get one. */
export function WithState({ id, source, tick, open, children }: { id: string; source: string; tick: unknown; open: (tab: string) => void; children: (s: State, inspect: (r: Ref) => void) => ReactNode }) {
  const { data, err, reload } = useLoad(() => projectState(id, source), tick)
  const [at, setAt] = useState<Ref | null>(null)
  if (!data) return err ? <ErrorPanel error={err} onRetry={reload} /> : <SkeletonRows />
  if (!data.state) return <Panel><Empty>The program was not read for its rules yet. Start Modernization does that first, in a few seconds. <button className="text-accent underline font-medium" onClick={() => open('')}>Go to the overview</button></Empty></Panel>
  const s = data.state, text = at && s.files[at.file_id]
  return (
    <div className="ki space-y-4">
      {data.old && <p role="status" className="border border-warn-border bg-warn-bg text-warn rounded-md px-4 py-2.5 text-sm font-medium">This was made from an earlier version of the source. Start Modernization again to bring it up to date.</p>}
      {children(s, setAt)}
      {at && text != null && <Panel title={`${at.file_id}, line ${at.start_line}${at.end_line > at.start_line ? ` to ${at.end_line}` : ''}`} actions={<Button variant="secondary" onClick={() => setAt(null)}>Close</Button>}><Code key={`${at.file_id}${at.start_line}`} text={text} label={at.file_id} mark={(n) => n >= at.start_line && n <= at.end_line} show={at.start_line} /></Panel>}
    </div>
  )
}
