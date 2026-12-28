import { useEffect, useState } from 'react'
import { ApiError, api, type AnyLanguage, type AnyTest, type Recognised, type TranslateJob, type TranslateOptions } from '../api'
import { useStore } from '../store'
import { DOES } from './Home'
import { Button, Chip, Empty, ErrorPanel, Panel } from '../ui'

const FIELD = 'h-9 px-2 rounded-[4px] border border-rule bg-surface text-sm'
const CODE = 'w-full font-mono text-[13px] leading-5 bg-surface p-3 resize-y'
const LAST = 'lg-translate-job'

/** Inputs typed by hand: one test each, divided by a line that holds only ---. */
export function splitInputs(text: string): { why: string; stdin: string }[] {
  return text.trim() ? text.replace(/\r\n/g, '\n').split(/^---$/m).map((t, i) => ({ why: `Your input ${i + 1}`, stdin: t.replace(/^\n/, '') })) : []
}

/** What the check says, in one line. Never more than the inputs that ran. */
export function verdict(job: TranslateJob, target: string): { tone: 'pass' | 'fail'; text: string } {
  const r = job.result!
  if (r.build_error) return { tone: 'fail', text: `The ${target} program does not compile` }
  const fresh = r.new_inputs ? `, and ${r.new_inputs.passed} of ${r.new_inputs.run} new inputs` : ''
  return { tone: r.match ? 'pass' : 'fail', text: `${r.passed} of ${r.tests.length} tests match the original${fresh}` }
}

/** What the upload is, in plain words. */
export function describe(w: Recognised, name: string): string {
  if (!w.module || !w.match) return w.language === 'cobol' && w.program_id ? `${w.program_id}, a ${w.kind} of your own` : `A ${name} program`
  const job = w.job ? `, run by the batch job ${w.job}` : ''
  const how = w.match === 'same' ? '' : w.match === 'renamed' ? ` It has another name here${w.changed_lines ? ` and differs in ${w.changed_lines} line${w.changed_lines > 1 ? 's' : ''}` : ''}.`
    : ` It is a changed copy: ${w.changed_lines} line${w.changed_lines > 1 ? 's differ' : ' differs'}.`
  return `${w.module}, a ${w.kind} of AWS CardDemo${job}. ${DOES[w.module] ?? ''}${DOES[w.module] ? '.' : ''}${how}`
}

/** Old code in, new code out: the program is recognised, and the original decides every expected output. */
export default function Translate() {
  const { ai } = useStore()
  const [opt, setOpt] = useState<TranslateOptions | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const [example, setExample] = useState('')
  const [file, setFile] = useState('')
  const [books, setBooks] = useState<Record<string, string>>({})
  const [source, setSource] = useState('')
  const [what, setWhat] = useState<Recognised | null>(null)
  const [looking, setLooking] = useState(false)
  const [from, setFrom] = useState('cobol')
  const [to, setTo] = useState('')
  const [mine, setMine] = useState<boolean | null>(null)
  const [target, setTarget] = useState('')
  const [inputs, setInputs] = useState('')
  const [id, setId] = useState<string | null>(() => sessionStorage.getItem(LAST))
  const [job, setJob] = useState<TranslateJob | null>(null)

  const load = () => { setErr(null); api.translateOptions().then(setOpt).catch(setErr) }
  useEffect(load, [])

  useEffect(() => {
    if (!id) return
    let stop = false, timer = 0
    const poll = () => api.translateJob(id).then((j) => {
      if (stop) return
      setJob(j)
      if (j.status === 'running') timer = window.setTimeout(poll, 1000)
    }).catch((e) => {
      if (stop) return
      setId(null); setJob(null)
      if (e instanceof ApiError && e.code !== 'not_found') setErr(e)
      sessionStorage.removeItem(LAST)
    })
    poll()
    return () => { stop = true; clearTimeout(timer) }
  }, [id])

  const running = job?.status === 'running' || (!!id && !job)
  const fresh = () => { setErr(null); setTo(''); setMine(null); setTarget(''); setJob(null); setId(null); sessionStorage.removeItem(LAST) }

  const recognise = async (name: string, text: string, copybooks: Record<string, string>) => {
    setLooking(true); setErr(null)
    try {
      const w = await api.recognise(name, text, copybooks)
      setWhat(w)
      if (w.language) setFrom(w.language)
    } catch (e) { setErr(e); setWhat(null) } finally { setLooking(false) }
  }
  const openOld = async (list: FileList | null) => {
    const all = Array.from(list ?? [])
    const main = all.find((f) => !/\.cpy$/i.test(f.name))
    const added = Object.fromEntries(await Promise.all(all.filter((f) => f !== main).map(async (f) => [f.name, await f.text()])))
    const copybooks = main ? added : { ...books, ...added }
    setBooks(copybooks)
    if (main) {
      const text = await main.text()
      fresh(); setExample(''); setFile(main.name); setSource(text)
      await recognise(main.name, text, copybooks)
    } else if (source) await recognise(file || 'program.cbl', source, copybooks)
  }
  const pick = (key: string) => {
    const e = opt?.examples.find((x) => x.id === key)
    fresh(); setExample(key); setFile(''); setBooks({}); setSource(e?.source ?? ''); setWhat(null)
    if (e) setFrom(e.language)
  }
  const start = async () => {
    setErr(null); setJob(null)
    try {
      const tests = splitInputs(inputs)
      const r = await api.translate({
        ...(example ? { example } : { source, source_language: from }), target_language: to,
        ...(mine ? { target_source: target } : {}), ...(tests.length && what?.check !== 'records' ? { tests } : {}),
      })
      sessionStorage.setItem(LAST, r.job_id); setId(r.job_id)
    } catch (e) { setErr(e) }
  }

  if (!opt) return <div className="p-10">{err ? <ErrorPanel error={err} onRetry={load} /> : <span className="text-muted">Loading the languages…</span>}</div>
  const own = opt.own_code
  const langName = (l: string) => opt.languages.find((x) => x.id === l)?.name ?? l
  const ex = opt.examples.find((e) => e.id === example)
  const known = !!ex || !!what?.check || (!!what && what.language === null)
  const allowed = own || !!ex || (what?.match === 'same')
  const done = job && job.status !== 'running' ? job.result : null
  const oldText = source || job?.source || ''

  return (
    <div className="px-4 lg:px-10 py-8 space-y-5 max-w-[1500px]">
      <h1 className="text-3xl font-bold">Convert old code to a new language</h1>
      <p className="text-muted max-w-3xl">Upload the old program. LegacyGuard recognises it, and the original, run here, decides what the right output is. The new code is compared with it on every test.</p>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-5 items-start">
        <Panel title="Old code" actions={
          <label className={`h-9 px-4 rounded-[4px] border border-accent bg-accent text-surface text-sm font-semibold inline-flex items-center whitespace-nowrap focus-within:outline-2 ${running ? 'opacity-40' : 'cursor-pointer hover:bg-ink'}`}>Upload a file
            <input type="file" multiple className="sr-only" disabled={running} onChange={(e) => { openOld(e.target.files); e.target.value = '' }} />
          </label>}>
          <div className="flex items-center gap-4 flex-wrap px-4 py-3 border-b border-line">
            <label className="flex items-center gap-2 text-sm font-medium">Or an example
              <select className={FIELD} value={example} disabled={running} onChange={(e) => pick(e.target.value)}>
                <option value="">Choose…</option>
                {opt.examples.map((e) => <option key={e.id} value={e.id}>{e.name} ({langName(e.language)})</option>)}
              </select>
            </label>
            {file && <span className="font-mono text-sm">{file}{Object.keys(books).length ? ` and ${Object.keys(books).length} copybook${Object.keys(books).length > 1 ? 's' : ''}` : ''}</span>}
          </div>
          <div aria-live="polite">
            {looking && <p className="px-4 py-3 border-b border-line text-sm">Recognising the program…</p>}
            {!looking && what && <Known what={what} name={langName(from)} />}
            {!looking && ex && <p className="px-4 py-3 border-b border-line text-sm"><b>{ex.name}, a {langName(ex.language)} program.</b> {ex.about}</p>}
          </div>
          <textarea wrap="off" className={CODE} rows={24} value={oldText} readOnly={!!example || running} spellCheck={false} aria-label="Old code"
            onChange={(e) => { setSource(e.target.value); setWhat(null); setFile('') }} onBlur={() => { if (source.trim() && !what && !ex && !looking) recognise(file || 'pasted', source, books) }}
            placeholder="Upload a file, or paste a program here. Add its copybooks (.cpy) in the same upload." />
          <p className="px-4 py-2.5 border-t border-line text-sm text-muted">{ai} reads the program to convert it. Use only code you are allowed to share.</p>
        </Panel>

        <Panel title={to || job ? `New code, ${langName(to || job!.target_language)}` : 'New code'} actions={done && <a className="text-sm font-semibold text-accent underline" href={api.translateZipUrl(job!.job_id)} download>Download code and tests</a>}>
          {!known && !job ? <Empty>Upload the old code first. Then choose the language of the new code.</Empty> : (
            <>
              {(known || !job) && <div className="px-4 py-4 space-y-4 border-b border-line">
                {what && what.language === null && <Lang label="Which language is the old code in?" value={from} onChange={setFrom} languages={opt.languages} disabled={running} />}
                <Lang label="Which language do you want to convert it to?" value={to} onChange={(v) => { setTo(v); setJob(null) }} languages={opt.languages} disabled={running} choose />
                {to && (
                  <fieldset disabled={running}>
                    <legend className="font-semibold mb-1.5">Do you already have the new code?</legend>
                    <label className="flex items-center gap-2 py-0.5"><input type="radio" name="mine" checked={mine === false} onChange={() => setMine(false)} />No, let {ai} write it</label>
                    <label className={`flex items-center gap-2 py-0.5 ${own ? '' : 'text-muted'}`}><input type="radio" name="mine" checked={mine === true} disabled={!own} onChange={() => setMine(true)} />Yes, I have it. Check it against the old code{own ? '' : ' (off on this server)'}</label>
                  </fieldset>
                )}
                {to && mine !== null && what?.check !== 'records' && (
                  <details><summary className="cursor-pointer text-sm font-semibold">Use your own test inputs (optional)</summary>
                    <label className="block text-sm mt-2">One input after another, with a line of --- between them. Leave this empty and {ai} proposes them.
                      <textarea wrap="off" className={`${CODE} mt-1 border border-line`} rows={5} value={inputs} disabled={running} spellCheck={false} onChange={(e) => setInputs(e.target.value)} /></label>
                  </details>
                )}
                {!allowed && <p className="text-sm text-warn">This server converts only the examples and unchanged CardDemo programs. To convert your own code, run LegacyGuard on your computer with LG_OWN_CODE=1.</p>}
                {to && mine !== null && <Button onClick={start} disabled={running || !allowed || (mine && !target.trim())}>{running ? 'Working…' : mine ? `Check the ${langName(to)} code` : `Write the ${langName(to)} code and check it`}</Button>}
              </div>}
              {mine && !done && (
                <>
                  <div className="px-4 py-2.5 flex gap-4 items-center text-sm border-b border-line">
                    <label className="font-semibold text-accent underline cursor-pointer focus-within:outline-2">Upload the new code
                      <input type="file" className="sr-only" disabled={running} onChange={async (e) => { const f = e.target.files?.[0]; e.target.value = ''; if (f) setTarget(await f.text()) }} />
                    </label><span className="text-muted">or paste it below</span>
                  </div>
                  {what?.contract && <details className="px-4 py-2.5 border-b border-line text-sm" open><summary className="cursor-pointer font-semibold">How the new code gets its files</summary><pre className="mt-2 font-mono text-[13px] whitespace-pre-wrap max-h-64 overflow-auto" tabIndex={0}>{what.contract}</pre></details>}
                  <textarea wrap="off" className={CODE} rows={18} value={target} disabled={running} spellCheck={false} aria-label="New code" onChange={(e) => setTarget(e.target.value)} />
                </>
              )}
              {job && <Progress job={job} />}
              {done && <pre className="px-3 py-3 font-mono text-[13px] leading-5 overflow-auto max-h-[36rem] border-t border-line" tabIndex={0} aria-label="New code">{done.code}</pre>}
            </>
          )}
        </Panel>
      </div>
      <ErrorPanel error={err} />
      {done && <Result job={job!} name={langName(job!.target_language)} />}
    </div>
  )
}

function Lang({ label, value, onChange, languages, disabled, choose }: { label: string; value: string; onChange: (v: string) => void; languages: AnyLanguage[]; disabled: boolean; choose?: boolean }) {
  return (
    <label className="block"><span className="font-semibold block mb-1.5">{label}</span>
      <select className={`${FIELD} min-w-48`} value={value} onChange={(e) => onChange(e.target.value)} disabled={disabled}>
        {choose && <option value="" disabled>Choose a language</option>}
        {languages.map((l) => <option key={l.id} value={l.id} disabled={!l.ready} title={l.reason}>{l.name}{l.ready ? '' : ' (not on this server)'}</option>)}
      </select>
    </label>
  )
}

function Known({ what, name }: { what: Recognised; name: string }) {
  return (
    <div className="px-4 py-3 border-b border-line text-sm space-y-1.5">
      {what.language ? <p><Chip tone="accent">Recognised</Chip> <b>{describe(what, name)}</b></p> : <p className="text-warn font-semibold">{what.reason}</p>}
      {(what.reads.length > 0 || what.writes.length > 0) && <p className="text-muted">Reads <span className="font-mono">{what.reads.join(', ') || 'no files'}</span>. Writes <span className="font-mono">{what.writes.join(', ') || 'no files, it prints'}</span>.</p>}
      {what.language && what.reason && <p className="text-warn font-semibold whitespace-pre-wrap">{what.reason}</p>}
    </div>
  )
}

function Progress({ job }: { job: TranslateJob }) {
  const busy = job.status === 'running'
  return (
    <>
      <ol className="px-4 py-3 text-sm space-y-1" aria-live="polite">{job.log.map((l, i) => <li key={i} className={busy && i === job.log.length - 1 ? 'font-semibold' : 'text-muted'}>{l}</li>)}{!busy && <li className="text-muted">Finished in {job.seconds} s.</li>}</ol>
      {job.error && <div className="px-4 pb-4"><pre className="whitespace-pre-wrap text-sm text-fail bg-fail-bg border border-fail-border rounded-[4px] p-3" role="alert">{job.error}</pre></div>}
    </>
  )
}

function Result({ job, name }: { job: TranslateJob; name: string }) {
  const r = job.result!, v = verdict(job, name)
  return (
    <Panel title={<span className={v.tone === 'pass' ? 'text-pass' : 'text-fail'}>{v.text}</span>}>
      <div className="px-4 py-3 text-sm space-y-2 border-b border-line">
        <p className="text-muted">{job.note}</p>
        {r.build_error && <pre className="whitespace-pre-wrap text-fail">{r.build_error}</pre>}
        {job.notes.length > 0 && <div><p className="font-semibold">What was easy to get wrong here, according to the model</p><ul className="list-disc pl-5">{job.notes.map((n, i) => <li key={i}>{n}</li>)}</ul></div>}
        {!!r.remarks?.length && <div><p className="font-semibold">Worth a look in the new code</p>
          <p className="text-muted">Found by reading it, without a model. The tests decide whether it is wrong.</p>
          <ul className="list-disc pl-5">{r.remarks.map((x, i) => <li key={i}>{x.line && <span className="font-mono">Line {x.line}: </span>}{x.text}</li>)}</ul></div>}
      </div>
      {r.tests.length === 0 ? <Empty>No tests.</Empty> : (
        <table className="data"><thead><tr><th>Test</th><th>Old code</th><th>New code</th><th></th></tr></thead>
          <tbody>{r.tests.map((t, i) => <TestRow key={i} t={t} compiled={!r.build_error} printed={job.module !== 'CBACT04C'} />)}</tbody></table>
      )}
    </Panel>
  )
}

function TestRow({ t, compiled, printed }: { t: AnyTest; compiled: boolean; printed: boolean }) {
  const [open, setOpen] = useState(false)
  const d = t.difference
  const Out = ({ o }: { o: AnyTest['actual'] }) => o && <pre className="font-mono text-[13px] max-h-64 max-w-[26rem] overflow-auto">{printed ? o.stdout || '(nothing printed)' : '(what it prints is not compared)'}{Object.entries(o.files).map(([n, c]) => `\n[${n}]\n${c}`)}{o.exit_code ? `\nexit code ${o.exit_code}` : ''}</pre>
  return (
    <>
      <tr>
        <td className="max-w-md"><button className="text-left hover:underline" aria-expanded={open} onClick={() => setOpen(!open)}>{t.why}</button></td>
        <td className="font-mono text-[13px]">{d ? d.expected : ''}</td><td className="font-mono text-[13px]">{d ? d.actual : ''}</td>
        <td className="whitespace-nowrap">{!compiled ? <Chip tone="warn">not run</Chip> : d ? <Chip tone="fail">{d.where.replace(/^OUT\./, '')}{d.line ? `, line ${d.line}` : ''}{d.field ? `, ${d.field}` : ''}</Chip> : <Chip tone="pass">match</Chip>}</td>
      </tr>
      {open && <tr><td className="align-top"><pre className="font-mono text-[13px] max-h-64 max-w-[26rem] overflow-auto">{t.stdin || '(empty input)'}{Object.entries(t.files).map(([n, c]) => `\n[${n}]\n${c}`)}</pre></td><td className="align-top"><Out o={t.expected} /></td><td className="align-top" colSpan={2}><Out o={t.actual} /></td></tr>}
    </>
  )
}
